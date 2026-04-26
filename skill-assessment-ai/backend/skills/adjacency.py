"""Skill adjacency graph for determining learnable skills."""
import yaml
from pathlib import Path
from typing import Dict, List, Set, Any
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class SkillNode:
    """Represents a skill in the adjacency graph."""

    def __init__(
        self,
        name: str,
        prerequisites: List[str],
        adjacent_skills: List[str],
        category: str
    ):
        """
        Initialize skill node.

        Args:
            name: Skill name
            prerequisites: Required prerequisite skills
            adjacent_skills: Skills that can be learned from this skill
            category: Skill category
        """
        self.name = name
        self.prerequisites = prerequisites
        self.adjacent_skills = adjacent_skills
        self.category = category


class SkillAdjacencyGraph:
    """Manages skill adjacency relationships."""

    def __init__(self, adjacency_file: str | None = None):
        """
        Initialize adjacency graph.

        Args:
            adjacency_file: Path to adjacency YAML file
        """
        self.adjacency_file = adjacency_file or settings.adjacency_file
        self.skills: Dict[str, SkillNode] = {}
        self.categories: Dict[str, Dict[str, Any]] = {}
        self._load_graph()

    def _load_graph(self):
        """Load adjacency graph from YAML file."""
        file_path = Path(self.adjacency_file)

        if not file_path.exists():
            logger.warning(f"Adjacency file not found: {file_path}")
            return

        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        # Load skills
        for skill_name, skill_data in data.get("skills", {}).items():
            self.skills[skill_name] = SkillNode(
                name=skill_name,
                prerequisites=skill_data.get("prerequisites", []),
                adjacent_skills=skill_data.get("adjacent_skills", []),
                category=skill_data.get("category", "unknown")
            )

        # Load categories
        self.categories = data.get("categories", {})

        logger.info(
            f"Loaded adjacency graph",
            extra={
                "skills_count": len(self.skills),
                "categories_count": len(self.categories)
            }
        )

    def get_adjacent_skills(self, skill_name: str) -> List[str]:
        """
        Get skills adjacent to (learnable from) a given skill.

        Args:
            skill_name: Source skill name

        Returns:
            List of adjacent skill names
        """
        skill = self.skills.get(skill_name)
        if not skill:
            return []
        return skill.adjacent_skills

    def get_prerequisites(self, skill_name: str) -> List[str]:
        """
        Get prerequisites for a skill.

        Args:
            skill_name: Target skill name

        Returns:
            List of prerequisite skill names
        """
        skill = self.skills.get(skill_name)
        if not skill:
            return []
        return skill.prerequisites

    def is_adjacent(self, from_skill: str, to_skill: str) -> bool:
        """
        Check if to_skill is learnable from from_skill.

        Args:
            from_skill: Source skill
            to_skill: Target skill

        Returns:
            True if to_skill is adjacent to from_skill
        """
        adjacent = self.get_adjacent_skills(from_skill)
        return to_skill in adjacent

    def can_learn(self, target_skill: str, known_skills: List[str]) -> bool:
        """
        Check if target skill can be learned given known skills.

        A skill can be learned if:
        1. All its prerequisites are in known_skills, OR
        2. It's adjacent to at least one known skill

        Args:
            target_skill: Skill to check
            known_skills: Skills the candidate knows

        Returns:
            True if the skill is learnable
        """
        if target_skill in known_skills:
            return True

        # Check prerequisites
        prerequisites = self.get_prerequisites(target_skill)
        if prerequisites and all(prereq in known_skills for prereq in prerequisites):
            return True

        # Check if adjacent to any known skill
        for known_skill in known_skills:
            if self.is_adjacent(known_skill, target_skill):
                return True

        return False

    def find_learning_paths(
        self,
        target_skill: str,
        known_skills: List[str],
        max_depth: int = 3
    ) -> List[List[str]]:
        """
        Find learning paths from known skills to target skill.

        Args:
            target_skill: Skill to reach
            known_skills: Skills the candidate knows
            max_depth: Maximum path length

        Returns:
            List of paths (each path is a list of skill names)
        """
        if target_skill in known_skills:
            return [[target_skill]]

        paths: List[List[str]] = []

        def dfs(current: str, path: List[str], visited: Set[str]):
            if len(path) > max_depth:
                return

            if current == target_skill:
                paths.append(path.copy())
                return

            # Explore adjacent skills
            current_node = self.skills.get(current)
            if not current_node:
                return

            for next_skill in current_node.adjacent_skills:
                if next_skill not in visited:
                    visited.add(next_skill)
                    path.append(next_skill)
                    dfs(next_skill, path, visited)
                    path.pop()
                    visited.remove(next_skill)

        # Start DFS from each known skill
        for known_skill in known_skills:
            if known_skill in self.skills:
                dfs(known_skill, [known_skill], {known_skill})

        return paths

    def get_category_info(self, category: str) -> Dict[str, Any]:
        """
        Get information about a skill category.

        Args:
            category: Category name

        Returns:
            Category metadata including learning curve and typical hours
        """
        return self.categories.get(category, {
            "learning_curve": "medium",
            "typical_hours_to_competent": 50
        })

    def estimate_learning_hours(self, skill_name: str) -> int:
        """
        Estimate hours needed to reach competent level in a skill.

        Args:
            skill_name: Skill to estimate

        Returns:
            Estimated hours (default 50 if not found)
        """
        skill = self.skills.get(skill_name)
        if not skill:
            return 50

        category_info = self.get_category_info(skill.category)
        return category_info.get("typical_hours_to_competent", 50)
