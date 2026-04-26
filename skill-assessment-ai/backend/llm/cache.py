"""LLM response caching to reduce API calls and improve demo consistency."""
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class LLMCache:
    """SQLite-based cache for LLM responses."""

    def __init__(self, db_path: str | None = None):
        """
        Initialize LLM cache.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path or settings.cache_database_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    response TEXT NOT NULL,
                    model TEXT NOT NULL,
                    temperature REAL NOT NULL,
                    max_tokens INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_cache_key ON llm_cache(cache_key)
            """)
            conn.commit()

    def _make_key(
        self,
        prompt: str,
        model: str,
        temperature: float,
        max_tokens: int
    ) -> str:
        """
        Generate cache key from parameters.

        Args:
            prompt: Input prompt
            model: Model name
            temperature: Temperature setting
            max_tokens: Max tokens setting

        Returns:
            MD5 hash of parameters
        """
        key_data = {
            "prompt": prompt,
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()

    def get(
        self,
        prompt: str,
        model: str,
        temperature: float,
        max_tokens: int
    ) -> str | None:
        """
        Get cached response if it exists.

        Args:
            prompt: Input prompt
            model: Model name
            temperature: Temperature setting
            max_tokens: Max tokens setting

        Returns:
            Cached response or None if not found
        """
        cache_key = self._make_key(prompt, model, temperature, max_tokens)

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT response FROM llm_cache WHERE cache_key = ?",
                (cache_key,)
            )
            row = cursor.fetchone()

            if row:
                logger.info("Cache hit", extra={"cache_key": cache_key[:8]})
                return row[0]

            logger.info("Cache miss", extra={"cache_key": cache_key[:8]})
            return None

    def set(
        self,
        prompt: str,
        response: str,
        model: str,
        temperature: float,
        max_tokens: int
    ):
        """
        Store response in cache.

        Args:
            prompt: Input prompt
            response: Generated response
            model: Model name
            temperature: Temperature setting
            max_tokens: Max tokens setting
        """
        cache_key = self._make_key(prompt, model, temperature, max_tokens)

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO llm_cache
                (cache_key, prompt, response, model, temperature, max_tokens)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (cache_key, prompt, response, model, temperature, max_tokens))
            conn.commit()

        logger.info("Cache stored", extra={"cache_key": cache_key[:8]})

    def clear(self):
        """Clear all cached responses."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM llm_cache")
            conn.commit()
        logger.info("Cache cleared")

    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM llm_cache")
            count = cursor.fetchone()[0]

            cursor = conn.execute("""
                SELECT
                    model,
                    COUNT(*) as count
                FROM llm_cache
                GROUP BY model
            """)
            by_model = {row[0]: row[1] for row in cursor.fetchall()}

        return {
            "total_entries": count,
            "by_model": by_model,
        }
