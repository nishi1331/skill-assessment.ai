"""Mock LLM client for testing."""
import json
from typing import Dict, Any, AsyncIterator
from .client import ILLMClient


class MockLLMClient(ILLMClient):
    """Mock LLM client that returns predefined responses."""

    def __init__(self, responses: Dict[str, str] | None = None):
        """
        Initialize mock client.

        Args:
            responses: Dictionary mapping prompt substrings to responses
        """
        self.responses = responses or {}
        self.call_count = 0
        self.last_prompt = None

    async def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> str:
        """Generate a mock response."""
        self.call_count += 1
        self.last_prompt = prompt

        # Check for matching response
        for key, response in self.responses.items():
            if key.lower() in prompt.lower():
                return response

        # Default response
        return "This is a mock response from the test LLM client."

    async def generate_stream(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> AsyncIterator[str]:
        """Generate a mock streaming response."""
        self.call_count += 1
        self.last_prompt = prompt

        # Get the response
        response = await self.generate(prompt, temperature, max_tokens, **kwargs)

        # Yield word by word
        words = response.split()
        for word in words:
            yield word + " "

    async def generate_json(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate a mock JSON response."""
        self.call_count += 1
        self.last_prompt = prompt

        # Check for matching response
        for key, response in self.responses.items():
            if key.lower() in prompt.lower():
                if isinstance(response, str):
                    return json.loads(response)
                return response

        # Return realistic mock data based on prompt type
        if "job description" in prompt.lower() or "jd" in prompt.lower():
            # Mock JD parsing response
            return {
                "title": "Mock Job Title",
                "company": "Mock Company",
                "required_skills": [
                    {
                        "skill_name": "Python",
                        "importance": "critical",
                        "target_proficiency": "Proficient",
                        "context": "Python is required for backend development",
                    },
                    {
                        "skill_name": "FastAPI",
                        "importance": "important",
                        "target_proficiency": "Competent",
                        "context": "FastAPI experience is required for API development",
                    },
                    {
                        "skill_name": "Docker",
                        "importance": "important",
                        "target_proficiency": "Competent",
                        "context": "Docker is used for containerized deployments",
                    },
                ],
                "nice_to_have_skills": [
                    {
                        "skill_name": "Kubernetes",
                        "importance": "preferred",
                        "target_proficiency": "Competent",
                        "context": "Kubernetes experience is a plus",
                    }
                ],
            }
        elif "resume" in prompt.lower() or "cv" in prompt.lower():
            # Mock resume parsing response
            return {
                "candidate_name": "Mock Candidate",
                "claimed_skills": ["Python", "FastAPI", "Docker"],
                "inferred_skills": ["REST APIs", "Microservices"],
                "experiences": [
                    {
                        "title": "Software Engineer",
                        "company": "Mock Corp",
                        "duration_months": 36,
                        "description": "Built backend services with Python and FastAPI",
                        "skills_mentioned": ["Python", "FastAPI"]
                    }
                ]
            }
        elif "evidence" in prompt.lower():
            # Mock evidence extraction
            return {
                "evidence_spans": ["This demonstrates competent knowledge"],
                "behavioral_markers": {
                    "specificity": 0.8,
                    "trade_off_awareness": 0.7,
                    "failure_mode_recognition": 0.6,
                },
                "bluff_indicators": {
                    "is_vague": False,
                    "contradicts_prior": False,
                    "deflects": False,
                    "no_examples": False,
                    "terminology_misuse": False,
                },
            }
        elif "question" in prompt.lower():
            # Mock question generation
            return {
                "question": "Can you explain how you would implement this feature?"
            }

        # Default JSON response
        return {"mock": True, "response": "This is a mock JSON response"}

    def reset(self):
        """Reset call count and last prompt."""
        self.call_count = 0
        self.last_prompt = None
