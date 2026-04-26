"""Learning plan data models."""
from pydantic import BaseModel, Field
from typing import List
from datetime import datetime
from enum import Enum
from .assessment import ProficiencyBand
from .conversation import DifficultyLevel


class ResourceType(str, Enum):
    """Types of learning resources."""
    COURSE = "course"
    DOCUMENTATION = "documentation"
    BOOK = "book"
    PROJECT = "project"
    VIDEO = "video"
    TUTORIAL = "tutorial"


class Resource(BaseModel):
    """A single learning resource."""
    title: str = Field(..., description="Resource title")
    type: ResourceType = Field(..., description="Type of resource")
    url: str = Field(..., description="Resource URL")
    estimated_hours: int = Field(..., description="Estimated time to complete")
    difficulty: DifficultyLevel = Field(..., description="Resource difficulty level")
    provenance: str = Field(..., description="Source of the resource")

    class Config:
        json_schema_extra = {
            "example": {
                "title": "FastAPI Official Tutorial",
                "type": "documentation",
                "url": "https://fastapi.tiangolo.com/tutorial/",
                "estimated_hours": 8,
                "difficulty": "competent",
                "provenance": "Official FastAPI documentation"
            }
        }


class LearningPlanItem(BaseModel):
    """A single item in the learning plan."""
    skill_name: str = Field(..., description="Skill to learn")
    current_band: ProficiencyBand = Field(..., description="Current proficiency level")
    target_band: ProficiencyBand = Field(..., description="Target proficiency level")
    why_adjacent: str = Field(..., description="Why this skill is learnable from current base")
    resources: List[Resource] = Field(default_factory=list, description="Curated learning resources")
    total_estimated_hours: int = Field(..., description="Total hours for this skill")
    practice_artifact: str = Field(..., description="Suggested practice project")
    week_number: int = Field(..., description="Week in the learning schedule")

    class Config:
        json_schema_extra = {
            "example": {
                "skill_name": "FastAPI",
                "current_band": "novice",
                "target_band": "competent",
                "why_adjacent": "You already know Python and Flask; FastAPI builds on similar patterns with type hints",
                "resources": [],
                "total_estimated_hours": 20,
                "practice_artifact": "Build a REST API with authentication and database integration",
                "week_number": 1
            }
        }


class LearningPlan(BaseModel):
    """Complete personalized learning plan."""
    id: str = Field(..., description="Unique plan identifier")
    assessment_id: str = Field(..., description="Associated assessment ID")
    items: List[LearningPlanItem] = Field(default_factory=list, description="All learning items")
    weekly_hour_budget: int = Field(10, description="Hours per week available for learning")
    total_weeks: int = Field(..., description="Total duration in weeks")
    schedule: dict = Field(default_factory=dict, description="Weekly schedule mapping")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Plan creation time")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "plan_001",
                "assessment_id": "assess_001",
                "items": [],
                "weekly_hour_budget": 10,
                "total_weeks": 8,
                "schedule": {
                    "week_1": ["FastAPI"],
                    "week_2": ["Docker"]
                },
                "created_at": "2024-04-25T11:30:00",
                "metadata": {}
            }
        }
