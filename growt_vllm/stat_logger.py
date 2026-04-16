"""Growt stat logger plugin for vLLM — exposes Prometheus metrics.

Registered via entry_points["vllm.stat_logger_plugins"].
vLLM calls this logger with inference stats after each batch.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Optional

logger = logging.getLogger("growt_vllm")


class GrowtStatLogger:
    """Custom vLLM stat logger that monitors inference health via Growt.

    Tracks:
    - Total inferences
    - Flagged inferences (anomalous based on Growt monitor)
    - Average latency of Growt checks
    - Rolling anomaly score

    These metrics are exposed via vLLM's Prometheus endpoint.
    """

    def __init__(self, api_url: str, api_key: str, session_id: Optional[str] = None) -> None:
        from growt_client import GrowtClient

        self._client = GrowtClient(api_url=api_url, api_key=api_key)
        self._session_id = session_id
        self._total = 0
        self._flagged = 0
        self._anomaly_sum = 0.0
        self._buffer: list[list[float]] = []
        self._buffer_limit = int(os.environ.get("GROWT_BUFFER_LIMIT", "100"))
        self._lock = threading.Lock()
        self._last_diagnosis: Optional[str] = None

    def log(self, stats: dict[str, Any]) -> None:
        """Called by vLLM after each inference batch with stats dict."""
        self._total += 1

        # If we have a session and embeddings are available, monitor
        if self._session_id and "model_output" in stats:
            try:
                output = stats["model_output"]
                if hasattr(output, "tolist"):
                    vector = output.flatten().tolist()[:1024]  # Cap dimensions
                    result = self._client.monitor_state(self._session_id, vector)

                    self._anomaly_sum += result.anomaly_score
                    if result.flagged:
                        self._flagged += 1
                        with self._lock:
                            self._buffer.append(vector)
                            if len(self._buffer) >= self._buffer_limit:
                                self._flush_buffer()
            except Exception as e:
                logger.debug("[Growt] Monitor check failed: %s", e)

    def info(self, type: str, msg: str) -> None:
        """vLLM info callback."""
        pass

    def get_stats(self) -> dict[str, float]:
        """Return Growt metrics for Prometheus exposure."""
        return {
            "growt:total_inferences": float(self._total),
            "growt:flagged_inferences": float(self._flagged),
            "growt:flagged_pct": (self._flagged / self._total * 100) if self._total > 0 else 0.0,
            "growt:anomaly_score_avg": (self._anomaly_sum / self._total) if self._total > 0 else 0.0,
            "growt:last_diagnosis": 1.0 if self._last_diagnosis == "SAFE" else 0.0,
        }

    def _flush_buffer(self) -> None:
        """Batch audit flagged vectors."""
        if not self._buffer or not self._session_id:
            return
        try:
            self._client.monitor_buffer_append(self._session_id, self._buffer)
            audit = self._client.monitor_buffer_audit(self._session_id)
            self._last_diagnosis = audit.diagnosis
            logger.info("[Growt] Buffer audit: %s (oracle=%s)", audit.diagnosis, audit.transfer_oracle)
        except Exception as e:
            logger.warning("[Growt] Buffer audit failed: %s", e)
        finally:
            self._buffer.clear()


class GrowtStatLoggerFactory:
    """Factory for creating GrowtStatLogger instances.

    vLLM calls this factory via the stat_logger_plugins entry point.
    """

    @staticmethod
    def create(**kwargs: Any) -> Optional[GrowtStatLogger]:
        api_key = os.environ.get("GROWT_API_KEY")
        api_url = os.environ.get("GROWT_API_URL", "https://api.transferoracle.ai")

        if not api_key or not os.environ.get("_GROWT_REGISTERED"):
            return None

        session_id = os.environ.get("GROWT_SESSION_ID")
        logger.info("[Growt] Stat logger created (session=%s)", session_id or "none")
        return GrowtStatLogger(api_url=api_url, api_key=api_key, session_id=session_id)
