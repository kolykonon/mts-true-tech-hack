"""Pipelines API entrypoint

Provides a minimal FastAPI application for the pipelines container so that
other services (UI/tests) can import and call the app without running Docker.

This module intentionally keeps behavior small and synchronous.
"""
from typing import Any, Dict, Optional
import os
import logging

from fastapi import FastAPI
from pydantic import BaseModel

# Read environment variables used by the pipelines service
DATABASE_URL = os.getenv("DATABASE_URL")
PIPELINES_API_KEY = os.getenv("PIPELINES_API_KEY")

# Configure basic logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger("pipelines.main")
logger.debug("Starting pipelines app (debug)")
logger.info("DATABASE_URL=%s, PIPELINES_API_KEY=%s", "***" if DATABASE_URL else None, "***" if PIPELINES_API_KEY else None)

# Import pipeline modules (minimal stubs expected to exist in the package)
try:
    from .router import router_pipeline
except Exception:  # pragma: no cover - defensive import
    router_pipeline = None
    logger.exception("Failed to import router_pipeline")

try:
    from .memory import memory_pipeline
except Exception:  # pragma: no cover - defensive import
    memory_pipeline = None
    logger.exception("Failed to import memory_pipeline")

app = FastAPI(title="pipelines", version="0.1.0")

# Let the memory and router modules perform any lightweight initialization
if memory_pipeline is not None and hasattr(memory_pipeline, "initialize"):
    try:
        memory_pipeline.initialize(DATABASE_URL)
    except Exception:  # pragma: no cover - defensive
        logger.exception("memory_pipeline.initialize failed")

if router_pipeline is not None and hasattr(router_pipeline, "register"):
    try:
        router_pipeline.register(app)
    except Exception:  # pragma: no cover - defensive
        logger.exception("router_pipeline.register failed")


class OrchestratorRequest(BaseModel):
    user_id: str
    session_id: str
    input_type: str
    content: Any
    manual_model: Optional[str] = None


@app.get("/health")
def health() -> Dict[str, str]:
    """Health endpoint used by orchestration tests and readiness checks."""
    return {"status": "ok"}


@app.post("/api/orchestrator")
def orchestrator(req: OrchestratorRequest):
    """Minimal orchestrator endpoint (stub).

    Returns a deterministic stub response so the UI and tests have a stable
    contract while the pipelines implementation is developed.
    """
    logger.info("orchestrator called user_id=%s session_id=%s input_type=%s", req.user_id, req.session_id, req.input_type)

    # Example of where routing/memory modules would be used. Keep optional
    # so tests can import the module even when those modules are minimal.
    debug: Dict[str, Any] = {}
    if router_pipeline is not None and hasattr(router_pipeline, "route_request"):
        try:
            debug_result = router_pipeline.route_request(req.dict())
            debug["router"] = debug_result
        except Exception:  # pragma: no cover - defensive
            logger.exception("router_pipeline.route_request failed")

    if memory_pipeline is not None and hasattr(memory_pipeline, "log_interaction"):
        try:
            memory_pipeline.log_interaction(req.user_id, req.session_id, req.dict())
            debug["memory"] = "logged"
        except Exception:  # pragma: no cover - defensive
            logger.exception("memory_pipeline.log_interaction failed")

    return {"reply": "(stub)", "selected_model": None, "debug": debug}
