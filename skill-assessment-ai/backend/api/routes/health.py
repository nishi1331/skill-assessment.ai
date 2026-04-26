"""Health check endpoints."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from ...core.config import settings
from ...llm.cache import LLMCache
from ..deps import get_llm_cache, get_storage
from ...storage.sqlite import SQLiteStorage

router = APIRouter()


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    llm_provider: str
    cache_stats: dict


@router.get("/health", response_model=HealthResponse)
async def health_check(
    cache: LLMCache = Depends(get_llm_cache),
    storage: SQLiteStorage = Depends(get_storage)
) -> HealthResponse:
    """
    Health check endpoint.

    Returns application status and basic stats.
    """
    cache_stats = cache.stats()

    return HealthResponse(
        status="healthy",
        version=settings.app_version,
        llm_provider=settings.llm_provider,
        cache_stats=cache_stats
    )
