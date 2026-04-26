"""Resume data models."""
from pydantic import BaseModel, Field
from typing import List


class Experience(BaseModel):
    """Work experience entry from a resume."""
    title: str = Field(..., description="Job title")
    company: str = Field(..., description="Company name")
    duration_months: int | None = Field(None, description="Duration in months")
    description: str = Field(..., description="Experience description")
    skills_mentioned: List[str] = Field(default_factory=list, description="Skills mentioned in this experience")


class Resume(BaseModel):
    """Complete resume with extracted information."""
    id: str = Field(..., description="Unique identifier")
    raw_text: str = Field(..., description="Original resume text")
    candidate_name: str | None = Field(None, description="Candidate's name")
    experiences: List[Experience] = Field(default_factory=list, description="Work experiences")
    claimed_skills: List[str] = Field(default_factory=list, description="Skills explicitly listed")
    inferred_skills: List[str] = Field(default_factory=list, description="Skills inferred from experience")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "resume_001",
                "raw_text": "John Doe\nSenior Software Engineer...",
                "candidate_name": "John Doe",
                "experiences": [
                    {
                        "title": "Senior Software Engineer",
                        "company": "StartupXYZ",
                        "duration_months": 24,
                        "description": "Built microservices using Python and FastAPI",
                        "skills_mentioned": ["Python", "FastAPI", "Docker"]
                    }
                ],
                "claimed_skills": ["Python", "FastAPI", "Docker", "Kubernetes"],
                "inferred_skills": ["Microservices", "API Design"],
                "metadata": {}
            }
        }
