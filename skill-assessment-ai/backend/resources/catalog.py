"""Learning resources catalog."""
import yaml
from pathlib import Path
from typing import List, Dict, Any
from ..models.learning_plan import Resource, ResourceType
from ..models.conversation import DifficultyLevel
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class ResourceCatalog:
    """Catalog of curated learning resources."""

    def __init__(self, resources_file: str | None = None):
        """
        Initialize resource catalog.

        Args:
            resources_file: Path to resources YAML file
        """
        self.resources_file = resources_file or settings.resources_file
        self.resources: Dict[str, List[Dict[str, Any]]] = {}
        self.practice_projects: Dict[str, List[str]] = {}
        self._load_catalog()

    def _load_catalog(self):
        """Load resources from YAML file."""
        file_path = Path(self.resources_file)

        if not file_path.exists():
            logger.warning(f"Resources file not found: {file_path}")
            return

        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.resources = data.get("resources", {})
        self.practice_projects = data.get("practice_projects", {})

        logger.info(
            f"Loaded resource catalog",
            extra={
                "skills_count": len(self.resources),
                "total_resources": sum(len(v) for v in self.resources.values())
            }
        )

    def get_resources_for_skill(
        self,
        skill_name: str,
        target_difficulty: DifficultyLevel | None = None,
        max_resources: int = 3
    ) -> List[Resource]:
        """
        Get curated resources for a skill.

        Args:
            skill_name: Skill to learn
            target_difficulty: Target proficiency level
            max_resources: Maximum number of resources to return

        Returns:
            List of Resource objects
        """
        skill_resources = self.resources.get(skill_name, [])

        if not skill_resources:
            logger.warning(f"No resources found for skill: {skill_name}")
            return []

        # Convert to Resource objects
        resources = []
        for resource_data in skill_resources:
            try:
                resource = Resource(
                    title=resource_data["title"],
                    type=ResourceType(resource_data["type"]),
                    url=resource_data["url"],
                    estimated_hours=resource_data["estimated_hours"],
                    difficulty=DifficultyLevel(resource_data["difficulty"]),
                    provenance=resource_data["provenance"]
                )
                resources.append(resource)
            except (KeyError, ValueError) as e:
                logger.warning(f"Invalid resource data for {skill_name}: {e}")
                continue

        # Filter by difficulty if specified
        if target_difficulty:
            # Get difficulty level as int for comparison
            difficulty_levels = {
                DifficultyLevel.NOVICE: 1,
                DifficultyLevel.ADVANCED_BEGINNER: 2,
                DifficultyLevel.COMPETENT: 3,
                DifficultyLevel.PROFICIENT: 4,
                DifficultyLevel.EXPERT: 5
            }
            target_level = difficulty_levels.get(target_difficulty, 3)

            # Filter resources at or near target level (±1 level)
            filtered = [
                r for r in resources
                if abs(difficulty_levels.get(r.difficulty, 3) - target_level) <= 1
            ]

            if filtered:
                resources = filtered

        # Sort by difficulty (easier first)
        difficulty_order = [
            DifficultyLevel.NOVICE,
            DifficultyLevel.ADVANCED_BEGINNER,
            DifficultyLevel.COMPETENT,
            DifficultyLevel.PROFICIENT,
            DifficultyLevel.EXPERT
        ]
        resources.sort(key=lambda r: difficulty_order.index(r.difficulty))

        # Return top N
        return resources[:max_resources]

    def get_practice_project(
        self,
        difficulty: DifficultyLevel,
        skill_name: str | None = None
    ) -> str:
        """
        Get a practice project suggestion.

        Args:
            difficulty: Difficulty level
            skill_name: Optional skill name for customization

        Returns:
            Practice project description
        """
        projects = self.practice_projects.get(difficulty.value, [])

        if not projects:
            # Fallback generic project
            return f"Build a production-grade application using {skill_name or 'the technology'}"

        # Return first project (could be randomized)
        project = projects[0]

        # Customize with skill name if provided
        if skill_name:
            project = f"{project} (focusing on {skill_name})"

        return project

    def estimate_total_hours(
        self,
        resources: List[Resource]
    ) -> int:
        """
        Calculate total estimated hours for a list of resources.

        Args:
            resources: List of resources

        Returns:
            Total hours
        """
        return sum(r.estimated_hours for r in resources)
