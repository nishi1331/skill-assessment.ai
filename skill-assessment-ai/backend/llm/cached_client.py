"""Cached LLM client wrapper."""
from typing import Dict, Any, AsyncIterator
from .client import ILLMClient
from .cache import LLMCache
from ..core.logging import get_logger

logger = get_logger(__name__)


class CachedLLMClient(ILLMClient):
    """
    LLM client wrapper that caches responses.

    Wraps any ILLMClient implementation and caches non-streaming responses.
    """

    def __init__(self, client: ILLMClient, cache: LLMCache | None = None, model_name: str = "unknown"):
        """
        Initialize cached client.

        Args:
            client: Underlying LLM client
            cache: Cache instance (creates new if None)
            model_name: Model name for cache keys
        """
        self.client = client
        self.cache = cache or LLMCache()
        self.model_name = model_name

    async def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> str:
        """Generate with caching."""
        # Check cache first
        cached_response = self.cache.get(
            prompt=prompt,
            model=self.model_name,
            temperature=temperature,
            max_tokens=max_tokens
        )

        if cached_response is not None:
            return cached_response

        # Generate new response
        response = await self.client.generate(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )

        # Store in cache
        self.cache.set(
            prompt=prompt,
            response=response,
            model=self.model_name,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return response

    async def generate_stream(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> AsyncIterator[str]:
        """
        Generate streaming response.

        Note: Streaming responses are NOT cached.
        """
        async for chunk in self.client.generate_stream(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        ):
            yield chunk

    async def generate_json(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate JSON with caching."""
        import json

        # Check cache first (store JSON as string)
        cached_response = self.cache.get(
            prompt=prompt + "_json",  # Different cache key for JSON
            model=self.model_name,
            temperature=temperature,
            max_tokens=max_tokens
        )

        if cached_response is not None:
            return json.loads(cached_response)

        # Generate using provider's JSON method
        result = await self.client.generate_json(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )

        # Cache the JSON as string
        self.cache.set(
            prompt=prompt + "_json",
            response=json.dumps(result),
            model=self.model_name,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return result
