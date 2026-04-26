"""Learning plan generation."""
import hashlib
from datetime import datetime
from typing import List, Dict
from ..models.assessment import Assessment, Gap, ProficiencyBand
from ..models.learning_plan import LearningPlan, LearningPlanItem
from ..models.conversation import DifficultyLevel
from ..skills.adjacency import SkillAdjacencyGraph
from ..resources.catalog import ResourceCatalog
from .gap_analyzer import GapAnalyzer
from ..core.logging import get_logger

logger = get_logger(__name__)


class LearningPlanGenerator:
    """Generates personalized learning plans from assessments."""

    def __init__(
        self,
        gap_analyzer: GapAnalyzer,
        resource_catalog: ResourceCatalog,
        adjacency_graph: SkillAdjacencyGraph
    ):
        """
        Initialize plan generator.

        Args:
            gap_analyzer: Gap analyzer
            resource_catalog: Resource catalog
            adjacency_graph: Skill adjacency graph
        """
        self.gap_analyzer = gap_analyzer
        self.resource_catalog = resource_catalog
        self.adjacency_graph = adjacency_graph

    def generate_plan(
        self,
        assessment: Assessment,
        weekly_hour_budget: int = 10,
        max_weeks: int = 12
    ) -> LearningPlan:
        """
        Generate a personalized learning plan.

        Args:
            assessment: Completed assessment
            weekly_hour_budget: Hours per week available for learning
            max_weeks: Maximum plan duration in weeks

        Returns:
            Complete learning plan
        """
        logger.info(
            f"Generating learning plan for assessment {assessment.id}",
            extra={
                "gaps": len(assessment.gaps),
                "weekly_budget": weekly_hour_budget
            }
        )

        # Prioritize gaps
        prioritized_gaps = self.gap_analyzer.prioritize_gaps(
            gaps=assessment.gaps,
            max_items=10  # Consider up to 10 gaps
        )

        # Get known skills (competent or better)
        known_skills = [
            sa.skill_name for sa in assessment.skill_assessments
            if sa.assessed_band in [
                ProficiencyBand.COMPETENT,
                ProficiencyBand.PROFICIENT,
                ProficiencyBand.EXPERT
            ]
        ]

        # Generate learning plan items
        plan_items: List[LearningPlanItem] = []
        total_hours_allocated = 0
        max_total_hours = weekly_hour_budget * max_weeks

        for gap in prioritized_gaps:
            # Skip if we've exceeded time budget
            if total_hours_allocated >= max_total_hours:
                break

            # Get learning foundation
            foundation_info = self.gap_analyzer.find_learning_foundation(
                target_skill=gap.skill_name,
                known_skills=known_skills
            )

            # Determine target difficulty for resources
            target_difficulty = self._map_band_to_difficulty(gap.required_band)

            # Get resources
            resources = self.resource_catalog.get_resources_for_skill(
                skill_name=gap.skill_name,
                target_difficulty=target_difficulty,
                max_resources=3
            )

            if not resources:
                # Skip skills without resources
                logger.warning(f"No resources found for {gap.skill_name}, skipping")
                continue

            # Calculate hours
            resource_hours = self.resource_catalog.estimate_total_hours(resources)
            practice_hours = self._estimate_practice_hours(gap.gap_size)
            total_hours = resource_hours + practice_hours

            # Check if we can fit this item
            if total_hours_allocated + total_hours > max_total_hours:
                # Try to fit a scaled-down version
                available_hours = max_total_hours - total_hours_allocated
                if available_hours < 10:  # Minimum 10 hours to be useful
                    break

                # Take fewer resources
                resources = resources[:2]
                total_hours = min(total_hours, available_hours)

            # Get practice project
            practice_artifact = self.resource_catalog.get_practice_project(
                difficulty=target_difficulty,
                skill_name=gap.skill_name
            )

            # Explain why this skill is learnable
            why_adjacent = self._explain_why_learnable(
                gap.skill_name,
                foundation_info,
                known_skills
            )

            # Create plan item
            plan_item = LearningPlanItem(
                skill_name=gap.skill_name,
                current_band=gap.current_band,
                target_band=gap.required_band,
                why_adjacent=why_adjacent,
                resources=resources,
                total_estimated_hours=total_hours,
                practice_artifact=practice_artifact,
                week_number=0  # Will be assigned during scheduling
            )

            plan_items.append(plan_item)
            total_hours_allocated += total_hours

        # Schedule items across weeks
        schedule = self._schedule_items(plan_items, weekly_hour_budget)

        # Calculate total weeks
        total_weeks = max(
            (item.week_number for item in plan_items),
            default=0
        ) + 1

        # Generate plan ID
        plan_id = f"plan_{hashlib.md5(assessment.id.encode()).hexdigest()[:12]}"

        # Create learning plan
        plan = LearningPlan(
            id=plan_id,
            assessment_id=assessment.id,
            items=plan_items,
            weekly_hour_budget=weekly_hour_budget,
            total_weeks=total_weeks,
            schedule=schedule,
            created_at=datetime.utcnow(),
            metadata={
                "total_hours": total_hours_allocated,
                "skills_count": len(plan_items),
                "prioritized_gaps": len(prioritized_gaps)
            }
        )

        logger.info(
            f"Learning plan generated: {plan_id}",
            extra={
                "items": len(plan_items),
                "total_hours": total_hours_allocated,
                "weeks": total_weeks
            }
        )

        return plan

    def _map_band_to_difficulty(self, band: ProficiencyBand) -> DifficultyLevel:
        """Map proficiency band to difficulty level."""
        mapping = {
            ProficiencyBand.NOVICE: DifficultyLevel.NOVICE,
            ProficiencyBand.ADVANCED_BEGINNER: DifficultyLevel.ADVANCED_BEGINNER,
            ProficiencyBand.COMPETENT: DifficultyLevel.COMPETENT,
            ProficiencyBand.PROFICIENT: DifficultyLevel.PROFICIENT,
            ProficiencyBand.EXPERT: DifficultyLevel.EXPERT
        }
        return mapping.get(band, DifficultyLevel.COMPETENT)

    def _estimate_practice_hours(self, gap_size: int) -> int:
        """Estimate practice hours needed based on gap size."""
        # Base practice hours
        base_hours = {
            1: 5,   # One band: 5 hours practice
            2: 15,  # Two bands: 15 hours practice
            3: 25,  # Three bands: 25 hours practice
            4: 35,  # Four bands: 35 hours practice
        }
        return base_hours.get(gap_size, 10)

    def _explain_why_learnable(
        self,
        skill_name: str,
        foundation_info: Dict,
        known_skills: List[str]
    ) -> str:
        """Generate explanation of why this skill is learnable."""
        foundation_skills = foundation_info.get("foundation_skills", [])

        if foundation_skills:
            primary_foundation = foundation_skills[0]
            return self.gap_analyzer.explain_adjacency(
                target_skill=skill_name,
                foundation_skill=primary_foundation
            )
        else:
            # No direct foundation, but still learnable
            if known_skills:
                return f"While not directly related to your current skills, {skill_name} is a valuable addition that complements your technical background."
            else:
                return f"{skill_name} is a foundational skill that will open doors to many adjacent technologies."

    def _schedule_items(
        self,
        items: List[LearningPlanItem],
        weekly_budget: int
    ) -> Dict[str, List[str]]:
        """
        Schedule learning items across weeks.

        Simple scheduling: fills weeks up to weekly_budget hours.

        Args:
            items: Learning plan items
            weekly_budget: Hours per week

        Returns:
            Dictionary mapping week numbers to skill names
        """
        schedule: Dict[str, List[str]] = {}
        current_week = 0
        current_week_hours = 0

        for item in items:
            # Check if item fits in current week
            if current_week_hours + item.total_estimated_hours > weekly_budget:
                # Move to next week
                current_week += 1
                current_week_hours = 0

            # Assign to current week
            item.week_number = current_week
            week_key = f"week_{current_week + 1}"

            if week_key not in schedule:
                schedule[week_key] = []

            schedule[week_key].append(item.skill_name)
            current_week_hours += item.total_estimated_hours

        return schedule
