"""Job Description data models."""
from pydantic import BaseModel, Field
from typing import List
from enum import Enum


class ImportanceLevel(str, Enum):
    """Skill importance levels in a job description."""
    CRITICAL = "critical"
    IMPORTANT = "important"
    PREFERRED = "preferred"


class SkillRequirement(BaseModel):
    """A single skill requirement from a job description."""
    skill_name: str = Field(..., description="Name of the skill")
    importance: ImportanceLevel = Field(..., description="How important this skill is")
    target_proficiency: str = Field(..., description="Expected proficiency level (e.g., 'Competent', 'Expert')")
    context: str = Field(..., description="How the skill is mentioned in the JD")


class JobDescription(BaseModel):
    """Complete job description with extracted requirements."""
    id: str = Field(..., description="Unique identifier")
    title: str = Field(default="Software Developer", description="Job title")
    company: str | None = Field(None, description="Company name")
    raw_text: str = Field(..., description="Original JD text")
    required_skills: List[SkillRequirement] = Field(default_factory=list, description="Must-have skills")
    nice_to_have_skills: List[SkillRequirement] = Field(default_factory=list, description="Preferred skills")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "jd_001",
                "title": "Senior Backend Engineer",
                "company": "TechCorp",
                "raw_text": "We are looking for a Senior Backend Engineer...",
                "required_skills": [
                    {
                        "skill_name": "Python",
                        "importance": "critical",
                        "target_proficiency": "Proficient",
                        "context": "5+ years of Python experience required"
                    }
                ],
                "nice_to_have_skills": [],
                "metadata": {}
            }
        }
