"""Gap analysis and learning path identification."""
from typing import List, Dict
from ..models.assessment import Assessment, Gap, ProficiencyBand
from ..models.jd import JobDescription
from ..skills.adjacency import SkillAdjacencyGraph
from ..core.logging import get_logger

logger = get_logger(__name__)


class GapAnalyzer:
    """Analyzes skill gaps and identifies learnable skills."""

    def __init__(self, adjacency_graph: SkillAdjacencyGraph):
        """
        Initialize gap analyzer.

        Args:
            adjacency_graph: Skill adjacency graph
        """
        self.adjacency_graph = adjacency_graph

    def prioritize_gaps(
        self,
        gaps: List[Gap],
        max_items: int = 5
    ) -> List[Gap]:
        """
        Prioritize gaps for learning plan.

        Prioritization criteria:
        1. Critical skills first
        2. Adjacent (learnable) skills over non-adjacent
        3. Smaller gaps over larger gaps (quick wins)

        Args:
            gaps: List of skill gaps
            max_items: Maximum gaps to return

        Returns:
            Prioritized list of gaps
        """
        logger.info(f"Prioritizing {len(gaps)} gaps")

        # Score each gap
        scored_gaps = []
        for gap in gaps:
            score = self._calculate_priority_score(gap)
            scored_gaps.append((gap, score))

        # Sort by score (descending)
        scored_gaps.sort(key=lambda x: x[1], reverse=True)

        # Take top N
        prioritized = [gap for gap, score in scored_gaps[:max_items]]

        logger.info(
            f"Prioritized to {len(prioritized)} gaps",
            extra={
                "top_skills": [g.skill_name for g in prioritized[:3]]
            }
        )

        return prioritized

    def _calculate_priority_score(self, gap: Gap) -> float:
        """
        Calculate priority score for a gap.

        Higher score = higher priority.

        Args:
            gap: Skill gap

        Returns:
            Priority score (0-100)
        """
        score = 0.0

        # Importance weight (40 points)
        importance_scores = {
            "critical": 40.0,
            "important": 25.0,
            "preferred": 10.0
        }
        score += importance_scores.get(gap.importance.value, 10.0)

        # Adjacency bonus (30 points)
        if gap.is_adjacent:
            score += 30.0

        # Gap size (smaller gaps = quicker wins, 20 points)
        # Inverse scoring: smaller gap = higher score
        if gap.gap_size == 1:
            score += 20.0
        elif gap.gap_size == 2:
            score += 15.0
        elif gap.gap_size == 3:
            score += 10.0
        else:
            score += 5.0

        # Current level bonus (10 points)
        # Higher current level = easier to improve
        band_levels = {
            ProficiencyBand.NOVICE: 0,
            ProficiencyBand.ADVANCED_BEGINNER: 2,
            ProficiencyBand.COMPETENT: 5,
            ProficiencyBand.PROFICIENT: 8,
            ProficiencyBand.EXPERT: 10
        }
        score += band_levels.get(gap.current_band, 0)

        return score

    def find_learning_foundation(
        self,
        target_skill: str,
        known_skills: List[str]
    ) -> Dict[str, any]:
        """
        Find which existing skills can serve as foundation for learning target skill.

        Args:
            target_skill: Skill to learn
            known_skills: Skills candidate knows well

        Returns:
            Dictionary with:
            - foundation_skills: List of skills that can help learn target
            - learning_paths: Possible learning paths
            - estimated_hours: Estimated time to learn
        """
        # Find adjacent skills
        foundation_skills = []
        for known_skill in known_skills:
            if self.adjacency_graph.is_adjacent(known_skill, target_skill):
                foundation_skills.append(known_skill)

        # Find learning paths
        learning_paths = self.adjacency_graph.find_learning_paths(
            target_skill=target_skill,
            known_skills=known_skills,
            max_depth=2
        )

        # Estimate hours
        estimated_hours = self.adjacency_graph.estimate_learning_hours(target_skill)

        # Adjust estimate based on foundation
        if foundation_skills:
            # Reduce time if there's a strong foundation
            estimated_hours = int(estimated_hours * 0.7)  # 30% reduction

        return {
            "foundation_skills": foundation_skills,
            "learning_paths": learning_paths,
            "estimated_hours": estimated_hours
        }

    def explain_adjacency(
        self,
        target_skill: str,
        foundation_skill: str
    ) -> str:
        """
        Generate human-readable explanation of why target is adjacent to foundation.

        Args:
            target_skill: Skill to learn
            foundation_skill: Foundation skill

        Returns:
            Explanation text
        """
        # Get skill info
        target_node = self.adjacency_graph.skills.get(target_skill)
        foundation_node = self.adjacency_graph.skills.get(foundation_skill)

        if not target_node or not foundation_node:
            return f"{target_skill} builds on programming fundamentals."

        # Check if same category
        if target_node.category == foundation_node.category:
            return f"You already know {foundation_skill}, which is in the same {foundation_node.category} category. {target_skill} builds on similar concepts and patterns."

        # Check prerequisites
        if foundation_skill in target_node.prerequisites:
            return f"{foundation_skill} is a prerequisite for {target_skill}. Your existing knowledge provides a strong foundation."

        # Check if foundation is adjacent to target
        if target_skill in foundation_node.adjacent_skills:
            return f"Your experience with {foundation_skill} directly translates to {target_skill}. The transition involves learning new syntax and patterns, but core concepts are similar."

        # Generic explanation
        return f"{target_skill} complements your {foundation_skill} skills. Learning both together creates a powerful skill combination."
