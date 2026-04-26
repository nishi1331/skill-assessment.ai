"""SQLite storage implementation using sqlmodel."""
import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from sqlmodel import SQLModel, Field, create_engine, Session, select, JSON, Column
from sqlalchemy import Text
from ..models.conversation import Transcript, ConversationTurn
from ..models.assessment import Assessment, SkillAssessment
from ..models.learning_plan import LearningPlan
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


# Database Models (SQLModel for persistence)

class TranscriptDB(SQLModel, table=True):
    """Database model for transcripts."""
    __tablename__ = "transcripts"

    session_id: str = Field(primary_key=True)
    jd_id: str
    resume_id: str
    turns_json: str = Field(sa_column=Column(Text))  # JSON string of turns
    started_at: datetime
    completed_at: Optional[datetime] = None
    metadata_json: str = Field(default="{}", sa_column=Column(Text))


class AssessmentDB(SQLModel, table=True):
    """Database model for assessments."""
    __tablename__ = "assessments"

    id: str = Field(primary_key=True)
    session_id: str
    jd_id: str
    resume_id: str
    skill_assessments_json: str = Field(sa_column=Column(Text))
    gaps_json: str = Field(sa_column=Column(Text))
    overall_match_score: float
    created_at: datetime
    metadata_json: str = Field(default="{}", sa_column=Column(Text))


class LearningPlanDB(SQLModel, table=True):
    """Database model for learning plans."""
    __tablename__ = "learning_plans"

    id: str = Field(primary_key=True)
    assessment_id: str
    items_json: str = Field(sa_column=Column(Text))
    weekly_hour_budget: int
    total_weeks: int
    schedule_json: str = Field(sa_column=Column(Text))
    created_at: datetime
    metadata_json: str = Field(default="{}", sa_column=Column(Text))


class SQLiteStorage:
    """SQLite-based storage for transcripts, assessments, and plans."""

    def __init__(self, db_path: str | None = None):
        """
        Initialize SQLite storage.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path or settings.database_path

        # Create data directory if it doesn't exist
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        # Create engine
        self.engine = create_engine(f"sqlite:///{self.db_path}")

        # Create tables
        SQLModel.metadata.create_all(self.engine)

        logger.info(f"Initialized SQLite storage at {self.db_path}")

    # Transcript operations

    def save_transcript(self, transcript: Transcript) -> None:
        """Save or update a transcript."""
        with Session(self.engine) as session:
            # Convert to DB model
            db_transcript = TranscriptDB(
                session_id=transcript.session_id,
                jd_id=transcript.jd_id,
                resume_id=transcript.resume_id,
                turns_json=json.dumps([turn.model_dump(mode='json') for turn in transcript.turns]),
                started_at=transcript.started_at,
                completed_at=transcript.completed_at,
                metadata_json=json.dumps(transcript.metadata)
            )

            # Merge (insert or update)
            session.merge(db_transcript)
            session.commit()

        logger.info(f"Saved transcript: {transcript.session_id}")

    def get_transcript(self, session_id: str) -> Optional[Transcript]:
        """Get a transcript by session ID."""
        with Session(self.engine) as session:
            db_transcript = session.get(TranscriptDB, session_id)

            if not db_transcript:
                return None

            # Convert to domain model
            turns = [
                ConversationTurn(**turn_data)
                for turn_data in json.loads(db_transcript.turns_json)
            ]

            return Transcript(
                session_id=db_transcript.session_id,
                jd_id=db_transcript.jd_id,
                resume_id=db_transcript.resume_id,
                turns=turns,
                started_at=db_transcript.started_at,
                completed_at=db_transcript.completed_at,
                metadata=json.loads(db_transcript.metadata_json)
            )

    def list_transcripts(self, limit: int = 100) -> List[Transcript]:
        """List recent transcripts."""
        with Session(self.engine) as session:
            statement = (
                select(TranscriptDB)
                .order_by(TranscriptDB.started_at.desc())
                .limit(limit)
            )
            results = session.exec(statement).all()

            transcripts = []
            for db_transcript in results:
                turns = [
                    ConversationTurn(**turn_data)
                    for turn_data in json.loads(db_transcript.turns_json)
                ]
                transcripts.append(
                    Transcript(
                        session_id=db_transcript.session_id,
                        jd_id=db_transcript.jd_id,
                        resume_id=db_transcript.resume_id,
                        turns=turns,
                        started_at=db_transcript.started_at,
                        completed_at=db_transcript.completed_at,
                        metadata=json.loads(db_transcript.metadata_json)
                    )
                )

            return transcripts

    # Assessment operations

    def save_assessment(self, assessment: Assessment) -> None:
        """Save or update an assessment."""
        with Session(self.engine) as session:
            db_assessment = AssessmentDB(
                id=assessment.id,
                session_id=assessment.session_id,
                jd_id=assessment.jd_id,
                resume_id=assessment.resume_id,
                skill_assessments_json=json.dumps([
                    sa.model_dump(mode='json') for sa in assessment.skill_assessments
                ]),
                gaps_json=json.dumps([gap.model_dump(mode='json') for gap in assessment.gaps]),
                overall_match_score=assessment.overall_match_score,
                created_at=assessment.created_at,
                metadata_json=json.dumps(assessment.metadata)
            )

            session.merge(db_assessment)
            session.commit()

        logger.info(f"Saved assessment: {assessment.id}")

    def get_assessment(self, assessment_id: str) -> Optional[Assessment]:
        """Get an assessment by ID."""
        with Session(self.engine) as session:
            db_assessment = session.get(AssessmentDB, assessment_id)

            if not db_assessment:
                return None

            # Convert to domain model
            from ..models.assessment import SkillAssessment, Gap

            skill_assessments = [
                SkillAssessment(**sa_data)
                for sa_data in json.loads(db_assessment.skill_assessments_json)
            ]

            gaps = [
                Gap(**gap_data)
                for gap_data in json.loads(db_assessment.gaps_json)
            ]

            return Assessment(
                id=db_assessment.id,
                session_id=db_assessment.session_id,
                jd_id=db_assessment.jd_id,
                resume_id=db_assessment.resume_id,
                skill_assessments=skill_assessments,
                gaps=gaps,
                overall_match_score=db_assessment.overall_match_score,
                created_at=db_assessment.created_at,
                metadata=json.loads(db_assessment.metadata_json)
            )

    def get_assessment_by_session(self, session_id: str) -> Optional[Assessment]:
        """Get an assessment by session ID."""
        with Session(self.engine) as session:
            statement = select(AssessmentDB).where(
                AssessmentDB.session_id == session_id
            )
            db_assessment = session.exec(statement).first()

            if not db_assessment:
                return None

            return self.get_assessment(db_assessment.id)

    def list_assessments(self, limit: int = 50) -> List[Assessment]:
        """List recent assessments."""
        with Session(self.engine) as session:
            statement = (
                select(AssessmentDB)
                .order_by(AssessmentDB.created_at.desc())
                .limit(limit)
            )
            results = session.exec(statement).all()

            assessments = []
            for db_assessment in results:
                assessment = self.get_assessment(db_assessment.id)
                if assessment:
                    assessments.append(assessment)

            return assessments

    # Learning plan operations

    def save_learning_plan(self, plan: LearningPlan) -> None:
        """Save or update a learning plan."""
        with Session(self.engine) as session:
            db_plan = LearningPlanDB(
                id=plan.id,
                assessment_id=plan.assessment_id,
                items_json=json.dumps([item.model_dump(mode='json') for item in plan.items]),
                weekly_hour_budget=plan.weekly_hour_budget,
                total_weeks=plan.total_weeks,
                schedule_json=json.dumps(plan.schedule),
                created_at=plan.created_at,
                metadata_json=json.dumps(plan.metadata)
            )

            session.merge(db_plan)
            session.commit()

        logger.info(f"Saved learning plan: {plan.id}")

    def get_learning_plan(self, plan_id: str) -> Optional[LearningPlan]:
        """Get a learning plan by ID."""
        with Session(self.engine) as session:
            db_plan = session.get(LearningPlanDB, plan_id)

            if not db_plan:
                return None

            # Convert to domain model
            from ..models.learning_plan import LearningPlanItem

            items = [
                LearningPlanItem(**item_data)
                for item_data in json.loads(db_plan.items_json)
            ]

            return LearningPlan(
                id=db_plan.id,
                assessment_id=db_plan.assessment_id,
                items=items,
                weekly_hour_budget=db_plan.weekly_hour_budget,
                total_weeks=db_plan.total_weeks,
                schedule=json.loads(db_plan.schedule_json),
                created_at=db_plan.created_at,
                metadata=json.loads(db_plan.metadata_json)
            )

    def get_learning_plan_by_assessment(
        self, assessment_id: str
    ) -> Optional[LearningPlan]:
        """Get a learning plan by assessment ID."""
        with Session(self.engine) as session:
            statement = select(LearningPlanDB).where(
                LearningPlanDB.assessment_id == assessment_id
            )
            db_plan = session.exec(statement).first()

            if not db_plan:
                return None

            return self.get_learning_plan(db_plan.id)

    def delete_all(self) -> None:
        """Delete all data (for testing/demo reset)."""
        with Session(self.engine) as session:
            session.exec("DELETE FROM transcripts")
            session.exec("DELETE FROM assessments")
            session.exec("DELETE FROM learning_plans")
            session.commit()

        logger.info("Deleted all data from database")
