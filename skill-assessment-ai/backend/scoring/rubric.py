"""Proficiency rubric loader and utilities."""
import yaml
from pathlib import Path
from typing import Dict, List, Any, Tuple
from ..models.assessment import ProficiencyBand
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class ProficiencyRubric:
    """Loads and provides access to proficiency rubric definitions."""

    def __init__(self, rubric_file: str | None = None):
        """
        Initialize rubric.

        Args:
            rubric_file: Path to rubric YAML file
        """
        self.rubric_file = rubric_file or settings.rubric_file
        self.bands: Dict[str, Dict[str, Any]] = {}
        self.behavioral_markers: Dict[str, Dict[str, Any]] = {}
        self.bluff_indicators: Dict[str, Dict[str, Any]] = {}
        self.confidence_rules: Dict[str, Any] = {}
        self.worked_examples: List[Dict[str, Any]] = []
        self._load_rubric()

    def _load_rubric(self):
        """Load rubric from YAML file."""
        file_path = Path(self.rubric_file)

        if not file_path.exists():
            logger.warning(f"Rubric file not found: {file_path}")
            return

        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self.bands = data.get("proficiency_bands", {})
        self.behavioral_markers = data.get("behavioral_markers", {})
        self.bluff_indicators = data.get("bluff_indicators", {})
        self.confidence_rules = data.get("confidence_rules", {})
        self.worked_examples = data.get("worked_examples", [])

        logger.info(
            f"Loaded proficiency rubric",
            extra={
                "bands_count": len(self.bands),
                "markers_count": len(self.behavioral_markers),
                "examples_count": len(self.worked_examples)
            }
        )

    def get_band_info(self, band: ProficiencyBand) -> Dict[str, Any]:
        """Get information about a proficiency band."""
        return self.bands.get(band.value, {})

    def get_band_from_score(self, score: float) -> ProficiencyBand:
        """
        Determine proficiency band from a numeric score (0-100).

        Args:
            score: Numeric score between 0 and 100

        Returns:
            Corresponding proficiency band
        """
        for band_name, band_info in self.bands.items():
            min_score = band_info.get("min_score", 0)
            max_score = band_info.get("max_score", 100)
            if min_score <= score <= max_score:
                return ProficiencyBand(band_name)

        # Default fallback
        if score < 21:
            return ProficiencyBand.NOVICE
        elif score < 41:
            return ProficiencyBand.ADVANCED_BEGINNER
        elif score < 66:
            return ProficiencyBand.COMPETENT
        elif score < 86:
            return ProficiencyBand.PROFICIENT
        else:
            return ProficiencyBand.EXPERT

    def calculate_confidence(
        self,
        behavioral_markers: Dict[str, float],
        bluff_flags: Dict[str, bool],
        turn_count: int,
        answer_length: int
    ) -> float:
        """
        Calculate confidence score based on various factors.

        Args:
            behavioral_markers: Dict of marker scores (0-1)
            bluff_flags: Dict of bluff indicator flags
            turn_count: Number of turns analyzed for this skill
            answer_length: Length of the answer in words

        Returns:
            Confidence score between 0 and 1
        """
        base = self.confidence_rules.get("base_confidence", 0.5)
        confidence = base

        # Apply modifiers based on answer characteristics
        if answer_length > 50:
            confidence += 0.1

        if behavioral_markers.get("specificity", 0) > 0.7:
            confidence += 0.15

        if behavioral_markers.get("trade_off_awareness", 0) > 0.6:
            confidence += 0.15

        if behavioral_markers.get("failure_mode_recognition", 0) > 0.5:
            confidence += 0.10

        if turn_count >= 3:
            confidence += 0.20

        # Apply penalties for bluff indicators
        if bluff_flags.get("is_vague", False):
            confidence -= 0.20

        if bluff_flags.get("contradicts_prior", False):
            confidence -= 0.30

        if bluff_flags.get("deflects", False):
            confidence -= 0.20

        if bluff_flags.get("no_examples", False):
            confidence -= 0.15

        if bluff_flags.get("terminology_misuse", False):
            confidence -= 0.25

        if answer_length < 20:
            confidence -= 0.15

        # Clamp to valid range
        max_conf = self.confidence_rules.get("max_confidence", 0.95)
        min_conf = self.confidence_rules.get("min_confidence", 0.15)

        return max(min_conf, min(max_conf, confidence))

    def get_score_modifiers(
        self,
        behavioral_markers: Dict[str, float]
    ) -> int:
        """
        Calculate score modifiers based on behavioral markers.

        Args:
            behavioral_markers: Dict of marker scores (0-1)

        Returns:
            Total score adjustment (-30 to +30)
        """
        modifier = 0

        # Specificity
        specificity = behavioral_markers.get("specificity", 0.5)
        if specificity < 0.3:
            modifier += self.behavioral_markers.get("specificity", {}).get("low", {}).get("score_modifier", -10)
        elif specificity > 0.7:
            modifier += self.behavioral_markers.get("specificity", {}).get("high", {}).get("score_modifier", 10)

        # Trade-off awareness
        trade_offs = behavioral_markers.get("trade_off_awareness", 0.5)
        if trade_offs < 0.3:
            modifier += self.behavioral_markers.get("trade_off_awareness", {}).get("low", {}).get("score_modifier", -5)
        elif trade_offs > 0.7:
            modifier += self.behavioral_markers.get("trade_off_awareness", {}).get("high", {}).get("score_modifier", 10)

        # Failure mode recognition
        failure_modes = behavioral_markers.get("failure_mode_recognition", 0.5)
        if failure_modes < 0.3:
            modifier += self.behavioral_markers.get("failure_mode_recognition", {}).get("low", {}).get("score_modifier", -5)
        elif failure_modes > 0.7:
            modifier += self.behavioral_markers.get("failure_mode_recognition", {}).get("high", {}).get("score_modifier", 10)

        return modifier
