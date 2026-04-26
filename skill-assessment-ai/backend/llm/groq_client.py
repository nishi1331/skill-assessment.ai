"""Groq LLM client implementation."""
import json
from typing import Dict, Any, AsyncIterator
from groq import AsyncGroq
from .client import ILLMClient
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class GroqClient(ILLMClient):
    """Groq API client implementation."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ):
        """
        Initialize Groq client.

        Args:
            api_key: Groq API key (defaults to settings)
            model: Model name (defaults to settings)
            temperature: Default temperature (defaults to settings)
            max_tokens: Default max tokens (defaults to settings)
        """
        self.api_key = api_key or settings.groq_api_key
        self.model = model or settings.groq_model
        self.default_temperature = temperature or settings.groq_temperature
        self.default_max_tokens = max_tokens or settings.groq_max_tokens

        if not self.api_key:
            raise ValueError("Groq API key is required")

        self.client = AsyncGroq(api_key=self.api_key)
        logger.info(f"Initialized Groq client with model: {self.model}")

    async def generate(
        self,
        prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs
    ) -> str:
        """Generate a response from Groq."""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature or self.default_temperature,
                max_tokens=max_tokens or self.default_max_tokens,
                **kwargs
            )

            content = response.choices[0].message.content
            logger.info(
                "Groq generation completed",
                extra={
                    "model": self.model,
                    "prompt_length": len(prompt),
                    "response_length": len(content),
                }
            )
            return content

        except Exception as e:
            logger.error(f"Groq generation failed: {str(e)}")
            raise

    async def generate_stream(
        self,
        prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs
    ) -> AsyncIterator[str]:
        """Generate a streaming response from Groq."""
        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature or self.default_temperature,
                max_tokens=max_tokens or self.default_max_tokens,
                stream=True,
                **kwargs
            )

            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error(f"Groq streaming failed: {str(e)}")
            raise

    async def generate_json(
        self,
        prompt: str,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate a JSON response from Groq."""
        # Add JSON instruction to prompt
        json_prompt = f"{prompt}\n\nRespond with valid JSON only, no markdown formatting."

        try:
            response = await self.generate(
                json_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )

            # Clean response (remove markdown code blocks if present)
            cleaned = response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            # Parse JSON
            result = json.loads(cleaned)
            logger.info("Groq JSON generation completed")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {str(e)}\nResponse: {response}")
            raise
        except Exception as e:
            logger.error(f"Groq JSON generation failed: {str(e)}")
            raise
