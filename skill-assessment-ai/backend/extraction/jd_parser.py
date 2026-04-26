"""Job Description parser using LLM."""
from typing import Dict, Any
from ..llm.client import ILLMClient
from ..models.jd import JobDescription, SkillRequirement, ImportanceLevel
from .prompt_loader import PromptLoader
from ..core.logging import get_logger

logger = get_logger(__name__)


class JDParser:
    """Parses job descriptions to extract skills and requirements."""

    def __init__(self, llm_client: ILLMClient):
        """
        Initialize JD parser.

        Args:
            llm_client: LLM client for extraction
        """
        self.llm_client = llm_client
        self.prompt_loader = PromptLoader()

    async def parse(self, jd_text: str, jd_id: str | None = None) -> JobDescription:
        """
        Parse a job description.

        Args:
            jd_text: Raw job description text
            jd_id: Optional ID (generated if not provided)

        Returns:
            Parsed JobDescription object
        """
        logger.info("Parsing job description", extra={"text_length": len(jd_text)})

        # Format prompt
        prompt = self.prompt_loader.format(
            "jd_parsing",
            jd_text=jd_text
        )

        # Call LLM
        try:
            response = await self.llm_client.generate_json(prompt)

            # Convert response to Pydantic models
            required_skills = [
                SkillRequirement(
                    skill_name=skill["skill_name"],
                    importance=ImportanceLevel(skill["importance"]),
                    target_proficiency=skill["target_proficiency"],
                    context=skill["context"]
                )
                for skill in response.get("required_skills", [])
            ]

            nice_to_have = [
                SkillRequirement(
                    skill_name=skill["skill_name"],
                    importance=ImportanceLevel(skill["importance"]),
                    target_proficiency=skill["target_proficiency"],
                    context=skill["context"]
                )
                for skill in response.get("nice_to_have_skills", [])
            ]

            # Generate ID if not provided
            if not jd_id:
                import hashlib
                jd_id = f"jd_{hashlib.md5(jd_text.encode()).hexdigest()[:8]}"

            # Handle None/missing values from LLM - use sensible defaults
            title = response.get("title") or "Software Developer"
            company = response.get("company")

            # If no skills found at all, add a generic skill to assess
            if not required_skills and not nice_to_have:
                logger.warning("No skills extracted from JD, adding default technical skills")
                required_skills = [
                    SkillRequirement(
                        skill_name="problem solving",
                        importance=ImportanceLevel.IMPORTANT,
                        target_proficiency="Competent",
                        context="General technical competency"
                    )
                ]

            jd = JobDescription(
                id=jd_id,
                title=title,
                company=company,
                raw_text=jd_text,
                required_skills=required_skills,
                nice_to_have_skills=nice_to_have,
            )

            logger.info(
                "Job description parsed successfully",
                extra={
                    "jd_id": jd_id,
                    "title": jd.title,
                    "required_skills_count": len(required_skills),
                    "nice_to_have_count": len(nice_to_have)
                }
            )

            return jd

        except Exception as e:
            logger.error(f"Failed to parse job description: {str(e)}")
            raise
