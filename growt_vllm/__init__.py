"""Growt structural audit plugin for vLLM.

Auto-discovered by vLLM via entry_points:
  - vllm.general_plugins: registers Growt monitor
  - vllm.stat_logger_plugins: exposes Prometheus metrics

Install: pip install growt-vllm
Then start vLLM normally — Growt plugin loads automatically.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger("growt_vllm")

__version__ = "0.2.0"


def register() -> None:
    """Called by vLLM's general_plugins entry point on startup.

    Sets up the Growt monitor if GROWT_API_KEY is set.
    """
    api_key = os.environ.get("GROWT_API_KEY")
    api_url = os.environ.get("GROWT_API_URL", "https://api.transferoracle.ai")

    if not api_key:
        logger.info("[Growt] GROWT_API_KEY not set — monitor disabled. Set env var to enable.")
        return

    logger.info("[Growt] Plugin registered. API: %s", api_url)
    logger.info("[Growt] Structural monitoring active. Metrics at /metrics (Prometheus)")

    # Store config for stat_logger to pick up
    os.environ.setdefault("_GROWT_REGISTERED", "1")
