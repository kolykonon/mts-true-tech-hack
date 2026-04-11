"""Memory stubs for the pipelines service.

This module provides a tiny in-memory logging facility used by the
orchestrator stub during tests.
"""
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger("pipelines.memory")

# simple in-memory store for test-time visibility
_store: Dict[str, Any] = {}


def initialize(database_url: Optional[str]) -> None:
    """Initialize memory or DB connections if needed.

    For the stub we only record that initialization was attempted.
    """
    logger.debug("memory_pipeline.initialize called database_url=%s", "***" if database_url else None)
    _store.clear()


def log_interaction(user_id: str, session_id: str, payload: Dict[str, Any]) -> None:
    """Record a simple interaction in the in-memory store."""
    key = f"{user_id}:{session_id}"
    _store.setdefault(key, []).append(payload)
    logger.debug("logged interaction for %s (total=%d)", key, len(_store.get(key, [])))


def get_interactions(user_id: str, session_id: str):
    """Return logged interactions for test inspection."""
    return _store.get(f"{user_id}:{session_id}", [])
