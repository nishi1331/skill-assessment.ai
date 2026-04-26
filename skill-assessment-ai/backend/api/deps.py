"""Dependency injection for FastAPI routes."""
from functools import lru_cache
from ..core.config import settings
from ..llm.client import ILLMClient
from ..llm.groq_client import GroqClient
from ..llm.mock_client import MockLLMClient
from ..llm.cached_client import CachedLLMClient
from ..llm.cache import LLMCache
from ..storage.sqlite import SQLiteStorage
from ..extraction.jd_parser import JDParser
from ..extraction.resume_parser import ResumeParser
from ..skills.adjacency import SkillAdjacencyGraph
from ..scoring.rubric import ProficiencyRubric
from ..scoring.scorer import DeterministicScorer
from ..agents.question_generator import AdaptiveQuestionGenerator
from ..agents.evidence_extractor import EvidenceExtractor
from ..agents.orchestrator import ConversationOrchestrator
from ..learning.gap_analyzer import GapAnalyzer
from ..learning.plan_generator import LearningPlanGenerator
from ..resources.catalog import ResourceCatalog
from ..core.logging import get_logger

logger = get_logger(__name__)


@lru_cache()
def get_storage() -> SQLiteStorage:
    """Get SQLite storage instance (singleton)."""
    return SQLiteStorage()


@lru_cache()
def get_llm_cache() -> LLMCache:
    """Get LLM cache instance (singleton)."""
    return LLMCache()


@lru_cache()
def get_base_llm_client() -> ILLMClient:
    """
    Get base LLM client based on settings (singleton).

    Returns:
        ILLMClient instance (Groq or Mock)
    """
    provider = settings.llm_provider.lower()

    if provider == "groq":
        logger.info("Using Groq LLM client")
        return GroqClient()
    elif provider == "mock":
        logger.info("Using Mock LLM client")
        return MockLLMClient()
    else:
        raise ValueError(f"Unknown LLM provider: {provider}. Supported: 'groq', 'mock'")


@lru_cache()
def get_llm_client() -> ILLMClient:
    """
    Get cached LLM client (singleton).

    Returns:
        Cached wrapper around base LLM client
    """
    base_client = get_base_llm_client()
    cache = get_llm_cache()
    model_name = settings.groq_model if settings.llm_provider == "groq" else "unknown"

    return CachedLLMClient(
        client=base_client,
        cache=cache,
        model_name=model_name
    )


@lru_cache()
def get_jd_parser() -> JDParser:
    """Get JD parser instance (singleton)."""
    llm_client = get_llm_client()
    return JDParser(llm_client=llm_client)


@lru_cache()
def get_resume_parser() -> ResumeParser:
    """Get resume parser instance (singleton)."""
    llm_client = get_llm_client()
    return ResumeParser(llm_client=llm_client, redact_pii=True)


@lru_cache()
def get_adjacency_graph() -> SkillAdjacencyGraph:
    """Get skill adjacency graph instance (singleton)."""
    return SkillAdjacencyGraph()


@lru_cache()
def get_rubric() -> ProficiencyRubric:
    """Get proficiency rubric instance (singleton)."""
    return ProficiencyRubric()


@lru_cache()
def get_scorer() -> DeterministicScorer:
    """Get deterministic scorer instance (singleton)."""
    rubric = get_rubric()
    return DeterministicScorer(rubric=rubric)


@lru_cache()
def get_question_generator() -> AdaptiveQuestionGenerator:
    """Get question generator instance (singleton)."""
    llm_client = get_llm_client()
    return AdaptiveQuestionGenerator(llm_client=llm_client)


@lru_cache()
def get_evidence_extractor() -> EvidenceExtractor:
    """Get evidence extractor instance (singleton)."""
    llm_client = get_llm_client()
    return EvidenceExtractor(llm_client=llm_client)


@lru_cache()
def get_orchestrator() -> ConversationOrchestrator:
    """Get conversation orchestrator instance (singleton)."""
    return ConversationOrchestrator(
        question_generator=get_question_generator(),
        evidence_extractor=get_evidence_extractor(),
        scorer=get_scorer(),
        adjacency_graph=get_adjacency_graph(),
        storage=get_storage()
    )


@lru_cache()
def get_resource_catalog() -> ResourceCatalog:
    """Get resource catalog instance (singleton)."""
    return ResourceCatalog()


@lru_cache()
def get_gap_analyzer() -> GapAnalyzer:
    """Get gap analyzer instance (singleton)."""
    return GapAnalyzer(adjacency_graph=get_adjacency_graph())


@lru_cache()
def get_plan_generator() -> LearningPlanGenerator:
    """Get learning plan generator instance (singleton)."""
    return LearningPlanGenerator(
        gap_analyzer=get_gap_analyzer(),
        resource_catalog=get_resource_catalog(),
        adjacency_graph=get_adjacency_graph()
    )
