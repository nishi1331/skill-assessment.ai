"""Parser regression tests."""
import pytest

from backend.extraction.jd_parser import JDParser
from backend.extraction.resume_parser import ResumeParser
from backend.llm.mock_client import MockLLMClient


@pytest.mark.asyncio
async def test_mock_llm_supports_jd_parser_contract():
    parser = JDParser(llm_client=MockLLMClient())

    jd = await parser.parse("Senior Backend Engineer. Required: Python, FastAPI, Docker.")

    assert jd.required_skills
    assert jd.required_skills[0].target_proficiency
    assert jd.required_skills[0].context


@pytest.mark.asyncio
async def test_resume_parser_defaults_nullable_experience_fields():
    llm = MockLLMClient(
        responses={
            "Parse the following resume": {
                "candidate_name": "Alex Johnson",
                "claimed_skills": ["Python"],
                "inferred_skills": [],
                "experiences": [
                    {
                        "title": None,
                        "company": None,
                        "duration_months": None,
                        "description": None,
                        "skills_mentioned": ["Python"],
                    }
                ],
            }
        }
    )
    parser = ResumeParser(llm_client=llm, redact_pii=False)

    resume = await parser.parse("Alex Johnson\nSkills: Python")

    experience = resume.experiences[0]
    assert experience.title == "Unknown Role"
    assert experience.company == "Unknown Company"
    assert experience.description == "No description extracted"
