# Scoring And Learning Plan Logic

## Principle

The system follows "LLM proposes, rubric disposes." The LLM is used for parsing, question generation, and extracting evidence from answers. The final proficiency band is assigned by deterministic scoring logic so the result is explainable and repeatable.

## Assessment Flow

1. Parse the job description into required and nice-to-have skills.
2. Parse the resume into claimed skills, inferred skills, and experience context.
3. Build an assessment order, prioritizing required skills.
4. Ask adaptive questions per skill.
5. Store every answered turn in SQLite.
6. Extract evidence spans and behavioral markers from each answer.
7. Score each skill with the rubric engine.
8. Compare scored bands with JD target bands.
9. Generate prioritized gaps and a weekly learning plan.

## Proficiency Bands

Bands are based on the Dreyfus model:

- `novice`: recognizes terms but needs guidance.
- `advanced_beginner`: can execute familiar tasks with limited trade-off awareness.
- `competent`: can solve common problems and explain practical choices.
- `proficient`: handles edge cases, trade-offs, and system-level reasoning.
- `expert`: demonstrates deep judgment, failure-mode awareness, and transfer across contexts.

The rubric definitions live in `backend/scoring/rubric_definitions.yaml`.

## Evidence Inputs

For each skill, the scorer receives:

- direct evidence quotes from transcript answers
- behavioral markers such as specificity, trade-off reasoning, and example quality
- bluff indicators such as vague language or lack of concrete examples
- turn IDs used for scoring

The Results page shows these quotes and the matched rule so the score is not a black box.

## Gap Priority

Each gap compares:

- current assessed band
- required JD band
- band delta
- JD importance: `critical`, `important`, or `preferred`
- adjacency to existing skills

The UI priority score is:

```text
gap_size * importance_weight * 10
```

Where:

- critical = 3
- important = 2
- preferred = 1

## Readiness Score

The dashboard readiness score is a weighted inverse gap score:

```text
100 - weighted_gap / max_possible_weighted_gap * 100
```

This gives a demo-friendly 0-100 number that responds to both severity and importance.

## Learning Plan

The learning plan generator:

1. prioritizes the largest and most important gaps
2. finds adjacent known skills when possible
3. pulls up to three curated resources from `backend/resources/resources.yaml`
4. estimates resource and practice hours
5. schedules work into weeks using the weekly hour budget
6. proposes a practice artifact for each skill

The frontend renders this as a weekly roadmap with checkboxes persisted in localStorage.

## Resume Optimizer

The resume optimizer is a thin demo slice:

- missing keywords are computed from a deterministic token set difference
- ATS-style score combines keyword coverage, section presence, and quantified achievements
- bullet rewrites use one LLM JSON call with deterministic fallback

It is useful for product demonstration, but intentionally not a full ATS simulation.
