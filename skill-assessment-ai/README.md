# Skill Assessment AI

Conversational skill assessment for job readiness. The app parses a job description and resume, asks adaptive interview-style questions, scores answers with a deterministic rubric, identifies gaps, and turns those gaps into a weekly learning roadmap.

## What It Does

- Parses JD and resume text or uploaded PDF/DOCX/TXT files.
- Runs a multi-turn adaptive assessment per required skill.
- Persists sessions, transcripts, assessments, and learning plans in SQLite.
- Produces explainable proficiency bands with evidence quotes and rubric rules.
- Shows a results dashboard with readiness score, radar chart, gap priority, XP, badges, and history.
- Generates a weekly learning roadmap with resources, practice artifacts, and local progress tracking.
- Includes a thin resume optimizer: missing keywords, ATS-style score, and bullet rewrites.

## Architecture

```mermaid
flowchart LR
  User[Candidate] --> React[React + Vite UI]
  React --> API[FastAPI /api/v1]
  API --> Parse[JD and Resume Parsers]
  API --> Orchestrator[Conversation Orchestrator]
  Orchestrator --> LLM[Groq or Mock LLM]
  Orchestrator --> Evidence[Evidence Extractor]
  Evidence --> Scorer[Deterministic Rubric Scorer]
  Scorer --> Gaps[Gap Analyzer]
  Gaps --> Plan[Learning Plan Generator]
  Plan --> Catalog[Resource Catalog YAML]
  API --> SQLite[(SQLite Storage)]
  SQLite --> React
```

## Tech Stack

- Backend: FastAPI, Pydantic v2, SQLite, pytest
- Frontend: React, TypeScript, Vite, Tailwind CSS, D3, Framer Motion, Zustand
- LLM: Groq Llama 3.3 70B through a cached client, with mock mode for local testing
- Storage: SQLite tables for transcripts, assessments, learning plans, and LLM cache

## Run Locally

Prerequisites: Python 3.11+, Node 18+, npm.

```bash
cd skill-assessment-ai
python -m venv ../venv
..\venv\Scripts\pip install -r requirements.txt
cd frontend
npm install
cd ..
```

Create `.env`:

```bash
LLM_PROVIDER=groq
GROQ_API_KEY=your_key_here
DATABASE_PATH=./data/skill_assessment.db
CACHE_DATABASE_PATH=./data/llm_cache.db
```

Start backend:

```bash
..\venv\Scripts\python.exe -m uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000
```

Start frontend:

```bash
cd frontend
npm run dev
```

Open:

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/api/docs
- Health: http://localhost:8000/api/v1/health

## Tests And Build

```bash
cd backend
..\..\venv\Scripts\python.exe -m pytest tests\unit -q

cd ..\frontend
npm run build
```

Current verification:

- Backend unit tests: 9 passed.
- Frontend production build: passed.
- Backend app import: passed.

## API Highlights

- `POST /api/v1/assess/start` starts an assessment from pasted text.
- `POST /api/v1/assess/upload-start` starts from uploaded JD/resume files.
- `POST /api/v1/assess/submit` submits an answer and returns next question metadata.
- `GET /api/v1/transcript/{session_id}` restores chat history and pending question.
- `GET /api/v1/assessment/session/{session_id}` returns final assessment and any saved plan.
- `POST /api/v1/learning-plan/{assessment_id}` creates or returns the roadmap.
- `POST /api/v1/resume/optimize` returns keyword gaps, ATS score, and bullet rewrites.
- `GET /api/v1/assessments` powers the history view.

## Samples

The `samples/` folder includes:

- `jd_senior_backend.json`
- `resume_candidate_a.json`
- `jd_extracted.txt`
- PDF JD/resume samples for upload testing

## Scoring

The detailed scoring writeup is in [docs/scoring.md](docs/scoring.md). The short version: the LLM helps extract evidence and ask questions, but final skill bands are assigned by deterministic rubric logic in `backend/scoring`.

## Known Limitations

- Resource quality depends on the curated YAML catalog; unsupported skills may produce an empty roadmap.
- Resume optimizer is intentionally thin for demo scope and should not be treated as a full ATS analyzer.
- Groq rate limits can affect live LLM calls; mock mode and cached responses help local testing.
- Historical comparison is local SQLite-based, not account-based.
