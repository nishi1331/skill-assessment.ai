"""Conversation data models."""
from pydantic import BaseModel, Field
from typing import List
from datetime import datetime
from enum import Enum


class DifficultyLevel(str, Enum):
    """Question difficulty levels mapped to proficiency bands."""
    NOVICE = "novice"
    ADVANCED_BEGINNER = "advanced_beginner"
    COMPETENT = "competent"
    PROFICIENT = "proficient"
    EXPERT = "expert"


class ConversationTurn(BaseModel):
    """A single turn in the assessment conversation."""
    turn_id: int = Field(..., description="Sequential turn identifier")
    skill_name: str = Field(..., description="Skill being assessed")
    question: str = Field(..., description="Question asked")
    question_difficulty: DifficultyLevel = Field(..., description="Difficulty level of the question")
    candidate_answer: str = Field(..., description="Candidate's response")
    evidence_spans: List[str] = Field(default_factory=list, description="Key phrases extracted from answer")
    behavioral_markers: dict = Field(default_factory=dict, description="Detected behavioral signals")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="When this turn occurred")

    class Config:
        json_schema_extra = {
            "example": {
                "turn_id": 1,
                "skill_name": "Docker",
                "question": "Explain the difference between ENTRYPOINT and CMD in a Dockerfile.",
                "question_difficulty": "competent",
                "candidate_answer": "ENTRYPOINT defines the executable...",
                "evidence_spans": ["defines the executable", "default arguments"],
                "behavioral_markers": {
                    "specificity": 0.7,
                    "trade_off_awareness": 0.5
                },
                "timestamp": "2024-04-25T10:30:00"
            }
        }


class Transcript(BaseModel):
    """Complete conversation transcript."""
    session_id: str = Field(..., description="Unique session identifier")
    jd_id: str = Field(..., description="Job description ID")
    resume_id: str = Field(..., description="Resume ID")
    turns: List[ConversationTurn] = Field(default_factory=list, description="All conversation turns")
    started_at: datetime = Field(default_factory=datetime.utcnow, description="Session start time")
    completed_at: datetime | None = Field(None, description="Session completion time")
    metadata: dict = Field(default_factory=dict, description="Additional session metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "sess_001",
                "jd_id": "jd_001",
                "resume_id": "resume_001",
                "turns": [],
                "started_at": "2024-04-25T10:00:00",
                "completed_at": None,
                "metadata": {}
            }
        }
