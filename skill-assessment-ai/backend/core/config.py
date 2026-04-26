"""Application configuration using pydantic-settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Literal


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application
    app_name: str = "Skill Assessment AI"
    app_version: str = "1.0.0"
    debug: bool = False

    # API
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"])

    # LLM Configuration
    llm_provider: Literal["groq", "mock"] = "groq"  # ollama not yet implemented
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"  # Updated to current supported model
    groq_temperature: float = 0.7
    groq_max_tokens: int = 1024

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:70b"

    # Storage
    database_path: str = "./data/skill_assessment.db"
    cache_database_path: str = "./data/llm_cache.db"

    # Conversation Settings
    max_turns_per_skill: int = 1
    min_turns_per_skill: int = 1

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "text"

    # Resources
    resources_file: str = "./backend/resources/resources.yaml"
    adjacency_file: str = "./backend/skills/adjacency.yaml"
    rubric_file: str = "./backend/scoring/rubric_definitions.yaml"


# Global settings instance
settings = Settings()
