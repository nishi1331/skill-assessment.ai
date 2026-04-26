"""Assessment data models."""
from pydantic import BaseModel, Field
from typing import List
from datetime import datetime
from enum import Enum
from .jd import ImportanceLevel


class ProficiencyBand(str, Enum):
    """Proficiency bands based on Dreyfus model."""
    NOVICE = "novice"
    ADVANCED_BEGINNER = "advanced_beginner"
    COMPETENT = "competent"
    PROFICIENT = "proficient"
    EXPERT = "expert"


class SkillAssessment(BaseModel):
    """Assessment result for a single skill."""
    skill_name: str = Field(..., description="Skill that was assessed")
    assessed_band: ProficiencyBand = Field(..., description="Determined proficiency level")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in assessment (0-1)")
    evidence_quotes: List[str] = Field(default_factory=list, description="Direct quotes from transcript")
    behavioral_markers: List[str] = Field(default_factory=list, description="Behavioral competencies demonstrated")
    rubric_rule_matched: str = Field(..., description="Which rubric criteria was matched")
    turns_analyzed: List[int] = Field(default_factory=list, description="Turn IDs used for scoring")
    reasoning: str = Field(..., description="Human-readable explanation of the score")

    class Config:
        json_schema_extra = {
            "example": {
                "skill_name": "Docker",
                "assessed_band": "competent",
                "confidence": 0.85,
                "evidence_quotes": [
                    "ENTRYPOINT defines the executable that always runs",
                    "CMD provides default arguments that can be overridden"
                ],
                "rubric_rule_matched": "Explains why, not just what; discusses trade-offs",
                "turns_analyzed": [1, 2, 3],
                "reasoning": "Candidate demonstrated solid understanding with specific examples and trade-off awareness"
            }
        }


class Gap(BaseModel):
    """Gap between required and current proficiency."""
    skill_name: str = Field(..., description="Skill with a gap")
    required_band: ProficiencyBand = Field(..., description="Required proficiency level")
    current_band: ProficiencyBand = Field(..., description="Current proficiency level")
    gap_size: int = Field(..., description="Band delta (number of levels)")
    importance: ImportanceLevel = Field(..., description="Importance in JD")
    is_adjacent: bool = Field(..., description="Can be learned from current skill base")

    class Config:
        json_schema_extra = {
            "example": {
                "skill_name": "Kubernetes",
                "required_band": "proficient",
                "current_band": "advanced_beginner",
                "gap_size": 2,
                "importance": "critical",
                "is_adjacent": True
            }
        }


class Assessment(BaseModel):
    """Complete assessment result."""
    id: str = Field(..., description="Unique assessment identifier")
    session_id: str = Field(..., description="Associated session ID")
    jd_id: str = Field(..., description="Job description ID")
    resume_id: str = Field(..., description="Resume ID")
    skill_assessments: List[SkillAssessment] = Field(default_factory=list, description="All skill assessments")
    gaps: List[Gap] = Field(default_factory=list, description="Identified skill gaps")
    overall_match_score: float = Field(..., ge=0.0, le=100.0, description="Overall match percentage (0-100)")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Assessment creation time")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "assess_001",
                "session_id": "sess_001",
                "jd_id": "jd_001",
                "resume_id": "resume_001",
                "skill_assessments": [],
                "gaps": [],
                "overall_match_score": 75.5,
                "created_at": "2024-04-25T11:00:00",
                "metadata": {}
            }
        }
