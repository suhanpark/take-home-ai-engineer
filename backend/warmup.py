from __future__ import annotations

from datetime import datetime, timezone
import logging
from threading import Lock, Thread
from time import perf_counter
from typing import Any

from backend.agent.orchestrator import process_all_claims
from backend.db import init_db
from backend.output import write_all_outputs


log = logging.getLogger(__name__)

_state_lock = Lock()
_warmup_thread: Thread | None = None
_warmup_state: dict[str, Any] = {
    "ready": False,
    "status": "starting",
    "phase": "Waiting to begin backend warmup.",
    "error": None,
    "started_at": None,
    "finished_at": None,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _update_state(**values: Any) -> None:
    with _state_lock:
        _warmup_state.update(values)


def get_warmup_status() -> dict[str, Any]:
    with _state_lock:
        return dict(_warmup_state)


def _run_warmup() -> None:
    started = perf_counter()
    log.info("warmup started")
    _update_state(
        ready=False,
        status="warming",
        phase="Initializing database and warm caches.",
        error=None,
        started_at=_utc_now(),
        finished_at=None,
    )

    try:
        log.info("warmup phase=init_db")
        init_db()
        _update_state(
            phase="Loading extraction model weights and rebuilding claims.",
        )
        log.info("warmup phase=process_all_claims")
        process_all_claims()
        _update_state(
            phase="Writing structured output artifacts.",
        )
        log.info("warmup phase=write_all_outputs")
        write_all_outputs()
    except Exception as exc:  # pragma: no cover - warmup failures are runtime concerns
        log.exception("backend warmup failed")
        _update_state(
            ready=False,
            status="failed",
            phase="Warmup failed.",
            error=str(exc),
            finished_at=_utc_now(),
        )
        return

    elapsed_ms = round((perf_counter() - started) * 1000, 1)
    _update_state(
        ready=True,
        status="ready",
        phase="Backend warmup complete.",
        error=None,
        finished_at=_utc_now(),
    )
    log.info("warmup completed elapsed_ms=%s", elapsed_ms)


def start_warmup() -> None:
    global _warmup_thread

    with _state_lock:
        if _warmup_thread is not None and _warmup_thread.is_alive():
            return
        _warmup_state.update(
            {
                "ready": False,
                "status": "starting",
                "phase": "Starting backend warmup.",
                "error": None,
                "started_at": None,
                "finished_at": None,
            }
        )
        _warmup_thread = Thread(target=_run_warmup, name="backend-warmup", daemon=True)
        _warmup_thread.start()
        log.info("warmup thread started name=%s", _warmup_thread.name)
