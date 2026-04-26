"""Unit tests for deterministic scorer."""
import pytest
from datetime import datetime
from backend.models.conversation import ConversationTurn, DifficultyLevel
from backend.models.assessment import ProficiencyBand
from backend.scoring.scorer import DeterministicScorer
from backend.scoring.rubric import ProficiencyRubric


@pytest.fixture
def scorer():
    """Create a scorer instance."""
    return DeterministicScorer()


@pytest.fixture
def rubric():
    """Create a rubric instance."""
    return ProficiencyRubric()


def test_score_skill_no_turns(scorer):
    """Test scoring with no conversation turns."""
    assessment = scorer.score_skill("Python", [])

    assert assessment.skill_name == "Python"
    assert assessment.assessed_band == ProficiencyBand.NOVICE
    assert assessment.confidence == 0.15
    assert len(assessment.evidence_quotes) == 0


def test_score_skill_novice_level(scorer):
    """Test scoring at novice level."""
    turns = [
        ConversationTurn(
            turn_id=1,
            skill_name="Docker",
            question="What is Docker?",
            question_difficulty=DifficultyLevel.NOVICE,
            candidate_answer="Docker is a containerization platform.",
            evidence_spans=["containerization platform"],
            behavioral_markers={
                "specificity": 0.2,
                "trade_off_awareness": 0.0,
                "failure_mode_recognition": 0.0
            },
            timestamp=datetime.utcnow()
        )
    ]

    assessment = scorer.score_skill("Docker", turns)

    assert assessment.skill_name == "Docker"
    assert assessment.assessed_band == ProficiencyBand.NOVICE
    assert 0.15 <= assessment.confidence <= 0.5
    assert len(assessment.evidence_quotes) > 0


def test_score_skill_competent_level(scorer):
    """Test scoring at competent level."""
    turns = [
        ConversationTurn(
            turn_id=1,
            skill_name="Docker",
            question="Explain the difference between ENTRYPOINT and CMD.",
            question_difficulty=DifficultyLevel.COMPETENT,
            candidate_answer=(
                "ENTRYPOINT defines the executable that always runs. "
                "CMD provides default arguments that can be overridden. "
                "I use ENTRYPOINT for the base command and CMD for flags. "
                "This lets users override flags without changing the entry point."
            ),
            evidence_spans=[
                "ENTRYPOINT defines the executable",
                "CMD provides default arguments",
                "lets users override flags"
            ],
            behavioral_markers={
                "specificity": 0.8,
                "trade_off_awareness": 0.7,
                "failure_mode_recognition": 0.5
            },
            timestamp=datetime.utcnow()
        ),
        ConversationTurn(
            turn_id=2,
            skill_name="Docker",
            question="How do you optimize Docker image size?",
            question_difficulty=DifficultyLevel.COMPETENT,
            candidate_answer=(
                "I use multi-stage builds to separate build dependencies from runtime. "
                "Also minimize layers by combining RUN commands and clean up caches. "
                "Choose minimal base images like alpine when possible."
            ),
            evidence_spans=[
                "multi-stage builds",
                "minimize layers",
                "alpine base images"
            ],
            behavioral_markers={
                "specificity": 0.85,
                "trade_off_awareness": 0.6,
                "failure_mode_recognition": 0.4
            },
            timestamp=datetime.utcnow()
        )
    ]

    assessment = scorer.score_skill("Docker", turns)

    assert assessment.skill_name == "Docker"
    assert assessment.assessed_band in [
        ProficiencyBand.COMPETENT,
        ProficiencyBand.PROFICIENT
    ]
    assert assessment.confidence >= 0.6
    assert len(assessment.evidence_quotes) > 0
    assert len(assessment.turns_analyzed) == 2


def test_score_skill_expert_level(scorer):
    """Test scoring at expert level."""
    turns = [
        ConversationTurn(
            turn_id=1,
            skill_name="Docker",
            question="Explain ENTRYPOINT vs CMD.",
            question_difficulty=DifficultyLevel.EXPERT,
            candidate_answer=(
                "ENTRYPOINT sets the container's main process. CMD provides defaults. "
                "Key nuance: if you use both, CMD becomes arguments to ENTRYPOINT. "
                "I use exec form ['python', 'app.py'] not shell form to avoid PID 1 issues—"
                "shell form wraps in /bin/sh -c, so signals don't propagate correctly. "
                "In production, I combine ENTRYPOINT with a startup script for signal forwarding."
            ),
            evidence_spans=[
                "PID 1 issues",
                "signals don't propagate correctly",
                "signal forwarding",
                "exec form vs shell form"
            ],
            behavioral_markers={
                "specificity": 0.95,
                "trade_off_awareness": 0.9,
                "failure_mode_recognition": 0.95
            },
            timestamp=datetime.utcnow()
        ),
        ConversationTurn(
            turn_id=2,
            skill_name="Docker",
            question="When would you NOT use Docker?",
            question_difficulty=DifficultyLevel.EXPERT,
            candidate_answer=(
                "For desktop GUI apps, Docker adds complexity without benefits. "
                "For high-performance computing with direct hardware access, "
                "the virtualization overhead can be significant. "
                "Also, in highly regulated environments where container runtime security "
                "hasn't been approved, traditional VMs might be required."
            ),
            evidence_spans=[
                "desktop GUI apps",
                "direct hardware access",
                "virtualization overhead",
                "regulated environments"
            ],
            behavioral_markers={
                "specificity": 0.9,
                "trade_off_awareness": 0.95,
                "failure_mode_recognition": 0.8
            },
            timestamp=datetime.utcnow()
        )
    ]

    assessment = scorer.score_skill("Docker", turns)

    assert assessment.skill_name == "Docker"
    assert assessment.assessed_band in [
        ProficiencyBand.PROFICIENT,
        ProficiencyBand.EXPERT
    ]
    assert assessment.confidence >= 0.75
    assert len(assessment.evidence_quotes) > 0


def test_deterministic_scoring(scorer):
    """Test that same input produces same output (determinism)."""
    turns = [
        ConversationTurn(
            turn_id=1,
            skill_name="Python",
            question="What is a decorator?",
            question_difficulty=DifficultyLevel.COMPETENT,
            candidate_answer="A function that wraps another function to add behavior.",
            evidence_spans=["wraps another function", "add behavior"],
            behavioral_markers={
                "specificity": 0.6,
                "trade_off_awareness": 0.4,
                "failure_mode_recognition": 0.3
            },
            timestamp=datetime.utcnow()
        )
    ]

    # Score twice
    assessment1 = scorer.score_skill("Python", turns)
    assessment2 = scorer.score_skill("Python", turns)

    # Should be identical
    assert assessment1.assessed_band == assessment2.assessed_band
    assert assessment1.confidence == assessment2.confidence
    assert assessment1.evidence_quotes == assessment2.evidence_quotes


def test_confidence_calculation(rubric):
    """Test confidence calculation logic."""
    # High confidence scenario
    confidence_high = rubric.calculate_confidence(
        behavioral_markers={
            "specificity": 0.9,
            "trade_off_awareness": 0.8,
            "failure_mode_recognition": 0.7
        },
        bluff_flags={
            "is_vague": False,
            "contradicts_prior": False,
            "deflects": False,
            "no_examples": False,
            "terminology_misuse": False
        },
        turn_count=4,
        answer_length=100
    )

    assert confidence_high >= 0.8

    # Low confidence scenario
    confidence_low = rubric.calculate_confidence(
        behavioral_markers={
            "specificity": 0.2,
            "trade_off_awareness": 0.1,
            "failure_mode_recognition": 0.0
        },
        bluff_flags={
            "is_vague": True,
            "contradicts_prior": True,
            "deflects": False,
            "no_examples": True,
            "terminology_misuse": False
        },
        turn_count=1,
        answer_length=15
    )

    assert confidence_low <= 0.3


def test_get_band_from_score(rubric):
    """Test band determination from numeric scores."""
    assert rubric.get_band_from_score(10) == ProficiencyBand.NOVICE
    assert rubric.get_band_from_score(30) == ProficiencyBand.ADVANCED_BEGINNER
    assert rubric.get_band_from_score(50) == ProficiencyBand.COMPETENT
    assert rubric.get_band_from_score(75) == ProficiencyBand.PROFICIENT
    assert rubric.get_band_from_score(95) == ProficiencyBand.EXPERT
