from __future__ import annotations

"""
GET /claims -> list seeded claims
GET /claims/{claim_id} -> current persisted claim state
POST /claims/{claim_id}/activate -> process one claim
POST /claims/{claim_id}/messages -> SSE chat stream
POST /claims/{claim_id}/incorporate-email -> process pending customer reply
GET /claims/{claim_id}/output -> structured output JSON
GET /priority -> prioritization JSON
"""

from contextlib import asynccontextmanager
import logging
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse

from backend.agent.orchestrator import (
    get_claim_snapshot,
    list_claim_files,
    list_claim_metadata,
    process_claim,
    resolve_claim_file,
)
from backend.agent.reply import incorporate_reply
from backend.output import build_claim_output
from backend.prioritize import compute_priority
from backend.logging_utils import configure_logging
from backend.streaming import chat_stream, encode_sse
from backend.warmup import get_warmup_status, start_warmup


configure_logging()
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("backend lifespan startup")
    start_warmup()
    yield
    log.info("backend lifespan shutdown")


app = FastAPI(title="Claims Processing Agent", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    """Return backend warmup status."""
    return {"ok": True, **get_warmup_status()}


@app.get("/claims")
def list_claims() -> list[dict]:
    """List all claims with summary state."""
    return list_claim_metadata()


@app.get("/claims/{claim_id}")
def get_claim(claim_id: str) -> dict:
    """Return one claim snapshot."""
    try:
        return get_claim_snapshot(claim_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/claims/{claim_id}/activate")
def activate_claim(claim_id: str) -> dict:
    """Process a claim folder immediately."""
    try:
        return process_claim(claim_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/claims/{claim_id}/incorporate-email")
def incorporate_email(claim_id: str) -> dict:
    """Process a pending customer reply."""
    try:
        return incorporate_reply(claim_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/claims/{claim_id}/output")
def claim_output(claim_id: str) -> dict:
    """Return the structured claim output payload."""
    try:
        return build_claim_output(claim_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/priority")
def priority() -> dict:
    """Return the prioritization artifact."""
    return compute_priority()


@app.get("/claims/{claim_id}/files")
def files(claim_id: str) -> list[dict]:
    """List source files for a claim."""
    try:
        return list_claim_files(claim_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/claims/{claim_id}/files/{filename:path}")
def file_view(claim_id: str, filename: str) -> FileResponse:
    """Serve a claim source file for browser viewing."""
    try:
        path = resolve_claim_file(claim_id, filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path)


@app.post("/claims/{claim_id}/messages")
async def messages(claim_id: str, body: dict[str, str]) -> StreamingResponse:
    """Stream a chat response for a claim."""
    request_id = uuid4().hex[:8]
    content = body.get("content", "")
    preview = " ".join(content.split())
    if len(preview) > 120:
        preview = preview[:117] + "..."
    log.info(
        "chat request started request_id=%s claim_id=%s content_chars=%s preview=%r",
        request_id,
        claim_id,
        len(content),
        preview,
    )

    async def event_source():
        try:
            async for event in chat_stream(claim_id, content, request_id=request_id):
                yield encode_sse(event)
        except Exception:
            log.exception(
                "chat request failed request_id=%s claim_id=%s",
                request_id,
                claim_id,
            )
            raise
        finally:
            log.info("chat request finished request_id=%s claim_id=%s", request_id, claim_id)

    return StreamingResponse(event_source(), media_type="text/event-stream")
