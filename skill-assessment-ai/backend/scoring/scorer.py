"""Deterministic skill scorer - pure functions, no LLM calls."""
from typing import List, Dict, Tuple
from ..models.conversation import ConversationTurn
from ..models.assessment import SkillAssessment, ProficiencyBand
from .rubric import ProficiencyRubric
from ..core.logging import get_logger

logger = get_logger(__name__)


class DeterministicScorer:
    """
    Deterministic scorer that produces reproducible scores from transcripts.

    CRITICAL: This class MUST NOT call the LLM. All scoring is based on:
    1. Evidence spans already extracted
    2. Behavioral markers already computed
    3. Rubric rules
    """

    def __init__(self, rubric: ProficiencyRubric | None = None):
        """
        Initialize scorer.

        Args:
            rubric: Proficiency rubric (creates new if None)
        """
        self.rubric = rubric or ProficiencyRubric()

    def score_skill(
        self,
        skill_name: str,
        turns: List[ConversationTurn]
    ) -> SkillAssessment:
        """
        Score a skill based on conversation turns.

        This is a PURE FUNCTION - same input always produces same output.

        Args:
            skill_name: Name of the skill being assessed
            turns: All conversation turns for this skill

        Returns:
            SkillAssessment with band, confidence, and evidence
        """
        if not turns:
            logger.warning(f"No turns provided for skill: {skill_name}")
            return self._create_default_assessment(skill_name)

        # Aggregate evidence from all turns
        all_evidence = []
        behavioral_scores = {
            "specificity": [],
            "trade_off_awareness": [],
            "failure_mode_recognition": []
        }
        bluff_flags_aggregate = {
            "is_vague": False,
            "contradicts_prior": False,
            "deflects": False,
            "no_examples": False,
            "terminology_misuse": False
        }

        total_answer_length = 0

        for turn in turns:
            # Collect evidence
            all_evidence.extend(turn.evidence_spans)

            # Collect behavioral markers
            markers = turn.behavioral_markers
            for key in behavioral_scores:
                if key in markers:
                    behavioral_scores[key].append(markers[key])

            # Aggregate bluff flags (any turn with flag = True)
            if "bluff_indicators" in markers:
                bluff_indicators = markers["bluff_indicators"]
                for key in bluff_flags_aggregate:
                    if bluff_indicators.get(key, False):
                        bluff_flags_aggregate[key] = True

            # Count answer length
            total_answer_length += len(turn.candidate_answer.split())

        # Average behavioral scores
        avg_behavioral = {
            key: (sum(values) / len(values) if values else 0.5)
            for key, values in behavioral_scores.items()
        }

        # Calculate base score from behavioral markers
        base_score = self._calculate_base_score(avg_behavioral, turns)

        # Apply score modifiers
        modifier = self.rubric.get_score_modifiers(avg_behavioral)
        final_score = max(0, min(100, base_score + modifier))

        # Determine proficiency band
        band = self.rubric.get_band_from_score(final_score)

        # Calculate confidence
        confidence = self.rubric.calculate_confidence(
            behavioral_markers=avg_behavioral,
            bluff_flags=bluff_flags_aggregate,
            turn_count=len(turns),
            answer_length=total_answer_length
        )

        # Get rubric rule that matched
        rubric_rule = self._get_matched_rule(band, avg_behavioral)

        # Generate reasoning
        reasoning = self._generate_reasoning(
            skill_name=skill_name,
            band=band,
            avg_behavioral=avg_behavioral,
            evidence_count=len(all_evidence),
            turn_count=len(turns)
        )

        # Extract demonstrated behavioral markers
        behavioral_marker_list = []
        if avg_behavioral.get("specificity", 0) > 0.6:
            behavioral_marker_list.append("Specific Examples")
        if avg_behavioral.get("trade_off_awareness", 0) > 0.6:
            behavioral_marker_list.append("Trade-off Awareness")
        if avg_behavioral.get("failure_mode_recognition", 0) > 0.6:
            behavioral_marker_list.append("Failure Mode Recognition")

        assessment = SkillAssessment(
            skill_name=skill_name,
            assessed_band=band,
            confidence=confidence,
            evidence_quotes=all_evidence[:10],  # Top 10 evidence spans
            behavioral_markers=behavioral_marker_list,
            rubric_rule_matched=rubric_rule,
            turns_analyzed=[t.turn_id for t in turns],
            reasoning=reasoning
        )

        logger.info(
            f"Scored skill: {skill_name}",
            extra={
                "skill_name": skill_name,
                "band": band.value,
                "confidence": confidence,
                "score": final_score,
                "turns": len(turns)
            }
        )

        return assessment

    def _calculate_base_score(
        self,
        behavioral_markers: Dict[str, float],
        turns: List[ConversationTurn]
    ) -> float:
        """
        Calculate base score from behavioral markers and turn quality.

        Args:
            behavioral_markers: Averaged behavioral scores
            turns: Conversation turns

        Returns:
            Base score (0-100)
        """
        # Start with average of behavioral markers (0-1 scale)
        avg_marker = sum(behavioral_markers.values()) / len(behavioral_markers)

        # Scale to 0-100
        score = avg_marker * 100

        # Bonus for multiple turns showing consistency
        if len(turns) >= 3:
            score += 5
        if len(turns) >= 5:
            score += 5

        # Bonus for escalating difficulty successfully
        difficulty_levels = [turn.question_difficulty.value for turn in turns]
        difficulty_map = {
            "novice": 1,
            "advanced_beginner": 2,
            "competent": 3,
            "proficient": 4,
            "expert": 5
        }
        max_difficulty = max(difficulty_map.get(d, 1) for d in difficulty_levels)
        score += (max_difficulty - 1) * 5  # Up to +20 for reaching expert questions

        return max(0, min(100, score))

    def _get_matched_rule(
        self,
        band: ProficiencyBand,
        behavioral_markers: Dict[str, float]
    ) -> str:
        """Get the rubric rule description that matched."""
        band_info = self.rubric.get_band_info(band)
        criteria = band_info.get("criteria", [])

        # Determine which criteria were met based on markers
        met_criteria = []

        if behavioral_markers.get("specificity", 0) > 0.6:
            met_criteria.append("Provides specific examples with details")

        if behavioral_markers.get("trade_off_awareness", 0) > 0.6:
            met_criteria.append("Discusses trade-offs and alternatives")

        if behavioral_markers.get("failure_mode_recognition", 0) > 0.6:
            met_criteria.append("Demonstrates awareness of edge cases and failure modes")

        if met_criteria:
            return "; ".join(met_criteria)

        # Fallback to first criterion from band
        if criteria:
            return criteria[0]

        return band_info.get("description", "")

    def _generate_reasoning(
        self,
        skill_name: str,
        band: ProficiencyBand,
        avg_behavioral: Dict[str, float],
        evidence_count: int,
        turn_count: int
    ) -> str:
        """Generate human-readable reasoning for the score."""
        reasons = []

        # Band description
        band_info = self.rubric.get_band_info(band)
        reasons.append(f"Assessed as {band.value}: {band_info.get('description', '')}")

        # Behavioral markers
        if avg_behavioral.get("specificity", 0) > 0.7:
            reasons.append("Demonstrated high specificity with concrete examples")
        elif avg_behavioral.get("specificity", 0) < 0.3:
            reasons.append("Answers lacked specific details and examples")

        if avg_behavioral.get("trade_off_awareness", 0) > 0.7:
            reasons.append("Showed strong understanding of trade-offs and alternatives")
        elif avg_behavioral.get("trade_off_awareness", 0) < 0.3:
            reasons.append("Did not discuss trade-offs or alternative approaches")

        if avg_behavioral.get("failure_mode_recognition", 0) > 0.7:
            reasons.append("Demonstrated awareness of edge cases and failure scenarios")

        # Evidence and turn count
        reasons.append(f"Based on {turn_count} conversation turns with {evidence_count} evidence spans extracted")

        return ". ".join(reasons) + "."

    def _create_default_assessment(self, skill_name: str) -> SkillAssessment:
        """Create a default assessment when no data is available."""
        return SkillAssessment(
            skill_name=skill_name,
            assessed_band=ProficiencyBand.NOVICE,
            confidence=0.15,
            evidence_quotes=[],
            rubric_rule_matched="No evidence available",
            turns_analyzed=[],
            reasoning="No conversation data available for assessment"
        )
