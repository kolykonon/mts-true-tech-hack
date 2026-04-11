"""
Minimal MWS client adapter used by the memory/embed flow.

Provides:
- call_mws(payload: dict) -> dict: sends a POST to MWS_BASE_URL with retries and timeouts.
- compute_embedding(text: str) -> list[float]: calls the embeddings endpoint (best-effort) and returns a placeholder
  embedding if MWS is unreachable.

Environment variables expected:
- MWS_BASE_URL: base URL for the MWS service (e.g. https://mws.example.com)
- MWS_GPT_KEY: API key for authorization

This module intentionally keeps behavior simple and deterministic where possible. It's a small adapter and
should be replaced/extended once the MWS API contract is finalized.
"""

from typing import Dict, Any, List
import os
import time
import logging

import requests

logger = logging.getLogger(__name__)

# Configurable retry/timeouts
MAX_RETRIES = 3
CONNECT_TIMEOUT = 3.0  # seconds
READ_TIMEOUT = 20.0  # seconds
DEFAULT_TIMEOUT = (CONNECT_TIMEOUT, READ_TIMEOUT)

MWS_BASE_URL = os.getenv("MWS_BASE_URL")
MWS_GPT_KEY = os.getenv("MWS_GPT_KEY")


class MWSUnavailableError(RuntimeError):
    pass


def call_mws(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    POST a JSON payload to the MWS service and return the parsed JSON response.

    Retries up to MAX_RETRIES times on network errors or 5xx responses.

    Args:
        payload: JSON-serializable payload to POST.

    Returns:
        Parsed JSON response as dict.

    Raises:
        MWSUnavailableError: if service could not be reached after retries or returns a non-JSON response.
    """
    if not MWS_BASE_URL:
        raise MWSUnavailableError("MWS_BASE_URL not configured")

    headers = {
        "Content-Type": "application/json",
    }
    if MWS_GPT_KEY:
        headers["Authorization"] = f"Bearer {MWS_GPT_KEY}"

    url = MWS_BASE_URL.rstrip("/") + "/v1/requests"

    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=DEFAULT_TIMEOUT)
            if 500 <= resp.status_code < 600:
                # server error, retry
                logger.warning("MWS server error (status=%s), attempt %d/%d", resp.status_code, attempt, MAX_RETRIES)
                last_exc = RuntimeError(f"server error: {resp.status_code}")
                time.sleep(0.5 * attempt)
                continue

            # try parse JSON
            try:
                return resp.json()
            except ValueError:
                logger.exception("MWS returned non-JSON response")
                raise MWSUnavailableError("MWS returned non-JSON response")

        except requests.RequestException as e:
            logger.warning("Request to MWS failed (attempt %d/%d): %s", attempt, MAX_RETRIES, e)
            last_exc = e
            time.sleep(0.5 * attempt)
            continue

    # exhausted retries
    logger.error("Exhausted retries trying to reach MWS")
    raise MWSUnavailableError(f"Could not reach MWS: {last_exc}")


def compute_embedding(text: str) -> List[float]:
    """
    Compute an embedding for `text` using the MWS embeddings endpoint.

    This function attempts a best-effort call to MWS. If MWS is not reachable, it returns a deterministic
    placeholder vector to keep downstream systems functioning during testing or degraded operation.

    NOTE: The exact embedding size and API contract are currently unknown; this function returns a
    768-dimension zero-vector as a conservative default. Replace with the real model/size once known.
    """
    # Desired embedding size (change when API contract known)
    EMBEDDING_SIZE = 768

    if not MWS_BASE_URL or not MWS_GPT_KEY:
        # quickly return a deterministic placeholder when not configured
        logger.info("MWS not configured, returning placeholder embedding of size %d", EMBEDDING_SIZE)
        return [0.0] * EMBEDDING_SIZE

    payload = {
        "type": "embeddings",
        "model": "mws-embedding-1",
        "input": text,
    }

    try:
        resp = call_mws(payload)
        # Expected contract (example): { "data": [{ "embedding": [..] }], "model": "..." }
        if isinstance(resp, dict) and "data" in resp and isinstance(resp["data"], list) and resp["data"]:
            first = resp["data"][0]
            emb = first.get("embedding")
            if isinstance(emb, list) and all(isinstance(x, (int, float)) for x in emb):
                return [float(x) for x in emb]

        # If response shape is unexpected, log and return placeholder
        logger.warning("Unexpected embedding response shape from MWS: %s", resp)
        return [0.0] * EMBEDDING_SIZE

    except MWSUnavailableError:
        logger.warning("MWS unavailable; returning placeholder embedding")
        return [0.0] * EMBEDDING_SIZE


# Simple example usage (kept out of top-level import):
# if __name__ == "__main__":
#     e = compute_embedding("hello world")
#     print(len(e))
