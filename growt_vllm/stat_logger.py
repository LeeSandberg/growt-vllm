"""Growt stat logger plugin for vLLM (V2).

Two monitoring modes:

**Scheduling Health (always active):**
  Monitors vLLM scheduling metrics — queue depth, preemptions, cache usage.
  Flags anomalous patterns (sudden queue spikes, cache exhaustion).
  Works for ALL model types (generation + embedding).

**Structural Monitor (when GROWT_SESSION_ID set):**
  For embedding/pooling models that output vectors directly.
  Monitors output distribution drift via /v1/monitor/state.
  NOT available for generation models (tokens, not vectors).

For generation model hidden state monitoring, use vLLM-Hook (IBM):
  pip install vllm-hook
  See: https://github.com/IBM/vLLM-Hook
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any, Optional

logger = logging.getLogger("growt_vllm")


class GrowtStatLogger:
    """vLLM stat logger that monitors inference health via Growt."""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        session_id: Optional[str] = None,
    ) -> None:
        from growt_client import GrowtClient

        self._client = GrowtClient(api_url=api_url, api_key=api_key)
        self._session_id = session_id
        self._structural_mode = session_id is not None

        # Scheduling health tracking
        self._total_steps = 0
        self._total_preemptions = 0
        self._max_queue_seen = 0
        self._kv_cache_alerts = 0

        # Structural monitoring (embedding models only)
        self._structural_total = 0
        self._structural_flagged = 0
        self._anomaly_sum = 0.0
        self._buffer: list[list[float]] = []
        self._buffer_limit = int(os.environ.get("GROWT_BUFFER_LIMIT", "100"))
        self._lock = threading.Lock()
        self._last_diagnosis: Optional[str] = None

        mode_str = "structural + scheduling" if self._structural_mode else "scheduling only"
        logger.info("[Growt] Stat logger initialized (%s)", mode_str)

    def record(
        self,
        scheduler_stats: Any = None,
        iteration_stats: Any = None,
        mm_cache_stats: Any = None,
        engine_idx: int = 0,
    ) -> None:
        """Called by vLLM after each scheduling step.

        This is the V1 stat logger interface (vLLM 0.9+).
        """
        self._total_steps += 1

        if scheduler_stats is not None:
            # Monitor scheduling health
            num_waiting = getattr(scheduler_stats, "num_waiting_reqs", 0)
            num_running = getattr(scheduler_stats, "num_running_reqs", 0)
            num_preempted = getattr(scheduler_stats, "num_corrupted_reqs", 0)
            kv_usage = getattr(scheduler_stats, "kv_cache_usage", 0)

            if num_waiting > self._max_queue_seen:
                self._max_queue_seen = num_waiting

            if num_preempted > 0:
                self._total_preemptions += num_preempted

            if isinstance(kv_usage, (int, float)) and kv_usage > 0.95:
                self._kv_cache_alerts += 1
                logger.warning("[Growt] KV cache usage %.1f%% — near exhaustion", kv_usage * 100)

    def log(self, stats: dict[str, Any]) -> None:
        """Legacy V0 stat logger interface (vLLM < 0.9)."""
        self._total_steps += 1

    def info(self, type: str, msg: str) -> None:
        """vLLM info callback."""
        pass

    def monitor_embedding(self, vector: list[float]) -> Optional[dict]:
        """Monitor a single embedding vector (call from io_processor).

        For embedding/pooling models only. Returns monitor result or None.
        """
        if not self._structural_mode or not self._session_id:
            return None

        try:
            result = self._client.monitor_state(self._session_id, vector[:1024])
            self._structural_total += 1
            self._anomaly_sum += result.anomaly_score

            if result.flagged:
                self._structural_flagged += 1
                with self._lock:
                    self._buffer.append(vector[:1024])
                    if len(self._buffer) >= self._buffer_limit:
                        self._flush_buffer()

            return {"status": result.status, "score": result.anomaly_score, "flagged": result.flagged}

        except Exception as e:
            logger.debug("[Growt] Monitor check failed: %s", e)
            return None

    def get_stats(self) -> dict[str, float]:
        """Return Growt metrics for Prometheus exposure."""
        stats = {
            "growt:scheduling_steps": float(self._total_steps),
            "growt:max_queue_depth": float(self._max_queue_seen),
            "growt:total_preemptions": float(self._total_preemptions),
            "growt:kv_cache_alerts": float(self._kv_cache_alerts),
        }

        if self._structural_mode:
            stats.update({
                "growt:structural_total": float(self._structural_total),
                "growt:structural_flagged": float(self._structural_flagged),
                "growt:structural_flagged_pct": (
                    self._structural_flagged / max(1, self._structural_total) * 100.0
                ),
                "growt:anomaly_score_avg": (
                    self._anomaly_sum / max(1, self._structural_total)
                ),
                "growt:last_diagnosis": 1.0 if self._last_diagnosis == "SAFE" else 0.0,
            })

        return stats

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
    """Factory for vLLM stat_logger_plugins entry point."""

    @staticmethod
    def create(**kwargs: Any) -> Optional[GrowtStatLogger]:
        api_key = os.environ.get("GROWT_API_KEY")
        api_url = os.environ.get("GROWT_API_URL", "https://api.transferoracle.ai")

        if not api_key or not os.environ.get("_GROWT_REGISTERED"):
            return None

        session_id = os.environ.get("GROWT_SESSION_ID")
        return GrowtStatLogger(api_url=api_url, api_key=api_key, session_id=session_id)
