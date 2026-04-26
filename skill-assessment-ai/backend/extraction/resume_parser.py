"""Resume parser using LLM."""
from typing import Dict, Any
from ..llm.client import ILLMClient
from ..models.resume import Resume, Experience
from .prompt_loader import PromptLoader
from .redaction import PIIRedactor
from ..core.logging import get_logger

logger = get_logger(__name__)


class ResumeParser:
    """Parses resumes to extract experiences and skills."""

    def __init__(self, llm_client: ILLMClient, redact_pii: bool = True):
        """
        Initialize resume parser.

        Args:
            llm_client: LLM client for extraction
            redact_pii: Whether to redact PII before sending to LLM
        """
        self.llm_client = llm_client
        self.prompt_loader = PromptLoader()
        self.redactor = PIIRedactor() if redact_pii else None
        self.redact_pii = redact_pii

    async def parse(self, resume_text: str, resume_id: str | None = None) -> Resume:
        """
        Parse a resume.

        Args:
            resume_text: Raw resume text
            resume_id: Optional ID (generated if not provided)

        Returns:
            Parsed Resume object
        """
        logger.info("Parsing resume", extra={"text_length": len(resume_text)})

        # Redact PII if enabled
        text_for_llm = resume_text
        redaction_map = None

        if self.redact_pii and self.redactor:
            text_for_llm, redaction_map = self.redactor.redact(resume_text)
            if any(redaction_map.values()):
                logger.info(
                    "PII redacted before parsing",
                    extra={
                        "emails": len(redaction_map.get("emails", [])),
                        "phones": len(redaction_map.get("phones", [])),
                    }
                )

        # Format prompt
        prompt = self.prompt_loader.format(
            "resume_parsing",
            resume_text=text_for_llm
        )

        # Call LLM
        try:
            response = await self.llm_client.generate_json(prompt)

            # Convert response to Pydantic models
            experiences = [
                Experience(
                    title=exp.get("title") or "Unknown Role",
                    company=exp.get("company") or "Unknown Company",
                    duration_months=exp.get("duration_months"),
                    description=exp.get("description") or "No description extracted",
                    skills_mentioned=exp.get("skills_mentioned", [])
                )
                for exp in response.get("experiences", [])
            ]

            # Generate ID if not provided
            if not resume_id:
                import hashlib
                resume_id = f"resume_{hashlib.md5(resume_text.encode()).hexdigest()[:8]}"

            resume = Resume(
                id=resume_id,
                raw_text=resume_text,  # Store original, not redacted
                candidate_name=response.get("candidate_name"),
                experiences=experiences,
                claimed_skills=response.get("claimed_skills", []),
                inferred_skills=response.get("inferred_skills", []),
                metadata={"pii_redacted": bool(redaction_map and any(redaction_map.values()))}
            )

            logger.info(
                "Resume parsed successfully",
                extra={
                    "resume_id": resume_id,
                    "candidate_name": resume.candidate_name,
                    "experiences_count": len(experiences),
                    "claimed_skills_count": len(resume.claimed_skills),
                    "inferred_skills_count": len(resume.inferred_skills)
                }
            )

            return resume

        except Exception as e:
            logger.error(f"Failed to parse resume: {str(e)}")
            raise
