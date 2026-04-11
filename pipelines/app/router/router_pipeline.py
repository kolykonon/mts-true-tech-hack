"""Router stubs for the pipelines service.

This module provides minimal plumbing functions that the application expects
when it starts. They are intentionally trivial so tests can import and run
without external dependencies.
"""
from typing import Any, Dict
import logging

logger = logging.getLogger("pipelines.router")


def register(app) -> None:
    """Register additional routes on the FastAPI app.

    This is a no-op placeholder. Keeping a function exported allows the
    application entrypoint to call it without checking for attribute existence.
    """
    logger.debug("router_pipeline.register called - no routes to add")


def route_request(request_data: Dict[str, Any]) -> Dict[str, Any]:
    """Placeholder to simulate routing decisions.

    Returns a small dict that the orchestrator can place into its debug map.
    """
    logger.debug("route_request called with keys=%s", list(request_data.keys()))
    return {"routed": False, "reason": "stub"}
