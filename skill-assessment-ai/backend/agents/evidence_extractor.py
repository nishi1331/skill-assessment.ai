"""Evidence extraction from candidate answers."""
from typing import Dict, Any
from ..llm.client import ILLMClient
from ..extraction.prompt_loader import PromptLoader
from ..core.logging import get_logger

logger = get_logger(__name__)


class EvidenceExtractor:
    """Extracts evidence and behavioral markers from answers."""

    def __init__(self, llm_client: ILLMClient):
        """
        Initialize evidence extractor.

        Args:
            llm_client: LLM client for analysis
        """
        self.llm_client = llm_client
        self.prompt_loader = PromptLoader()

    async def extract(
        self,
        question: str,
        answer: str,
        skill_name: str
    ) -> Dict[str, Any]:
        """
        Extract evidence and behavioral markers from an answer.

        Args:
            question: The question that was asked
            answer: The candidate's answer
            skill_name: Skill being assessed

        Returns:
            Dictionary with:
            - evidence_spans: List of key phrases
            - behavioral_markers: Dict of marker scores (0-1)
            - bluff_indicators: Dict of boolean flags
        """
        logger.info(
            "Extracting evidence",
            extra={
                "skill_name": skill_name,
                "answer_length": len(answer)
            }
        )

        # Format prompt
        prompt = self.prompt_loader.format(
            "evidence_extraction",
            question=question,
            answer=answer,
            skill_name=skill_name
        )

        # Call LLM
        try:
            response = await self.llm_client.generate_json(prompt)

            # Validate and normalize response
            evidence_spans = response.get("evidence_spans", [])
            behavioral_markers = response.get("behavioral_markers", {})
            bluff_indicators = response.get("bluff_indicators", {})

            # Ensure all required markers are present
            behavioral_markers.setdefault("specificity", 0.5)
            behavioral_markers.setdefault("trade_off_awareness", 0.5)
            behavioral_markers.setdefault("failure_mode_recognition", 0.5)

            # Ensure all bluff indicators are present
            bluff_indicators.setdefault("is_vague", False)
            bluff_indicators.setdefault("contradicts_prior", False)
            bluff_indicators.setdefault("deflects", False)
            bluff_indicators.setdefault("no_examples", False)
            bluff_indicators.setdefault("terminology_misuse", False)

            # Combine into result
            result = {
                "evidence_spans": evidence_spans,
                "behavioral_markers": behavioral_markers,
                "bluff_indicators": bluff_indicators
            }

            logger.info(
                "Evidence extracted",
                extra={
                    "skill_name": skill_name,
                    "evidence_count": len(evidence_spans),
                    "specificity": behavioral_markers["specificity"],
                    "is_vague": bluff_indicators["is_vague"]
                }
            )

            return result

        except Exception as e:
            logger.error(f"Failed to extract evidence: {str(e)}")
            # Return safe defaults
            return {
                "evidence_spans": [],
                "behavioral_markers": {
                    "specificity": 0.5,
                    "trade_off_awareness": 0.5,
                    "failure_mode_recognition": 0.5
                },
                "bluff_indicators": {
                    "is_vague": False,
                    "contradicts_prior": False,
                    "deflects": False,
                    "no_examples": False,
                    "terminology_misuse": False
                }
            }
