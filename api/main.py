"""Session 4: the Dukkan team of agents as a web service.

    uvicorn api.main:app --port 8080          # from the repo root, course venv
    docker compose up --build api             # the same, in a container (see docs/deploy_dry_run.md)

Routes
    GET  /health        is the service up? (Docker and any platform poll this)
    POST /chat          {"message": ..., "session_id": optional} -> {"reply", "session_id", "pending", ...}
    POST /confirm       {"session_id", "confirmation_id", "confirmed": true|false} -> the agent carries on
    POST /chat/stream   same body as /chat; Server-Sent Events: status, text, confirmation, done

What the API adds around the agent (slide "From adk web to a service"):
    - input check before the agent runs, and redaction of every reply (Lab 3a);
      the agents keep their own callbacks too, so a request that skips the API is still guarded
    - a rate limit per session (or per client when there's no session yet): 429 + Retry-After
    - a timeout per request: 504
    - a step limit per request (ADK_MAX_LLM_CALLS)
    - one Langfuse trace per request, tagged with team and prompt version (observability.py)

Interactive docs: http://localhost:8080/docs
"""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import re
import sys
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "agents"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse  # noqa: E402
from google.genai import types  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import observability  # noqa: E402
from dukkan import config  # noqa: E402
from dukkan.guardrails.input_check import check_input, refusal_for  # noqa: E402
from dukkan.guardrails.redact import install_log_redaction, redact  # noqa: E402
from dukkan.service import CONFIRMATION_CALL, AgentService, ChatResult, _pending_from, _text  # noqa: E402

log = logging.getLogger("dukkan.api")

STATUS_MESSAGES = {
    "transfer_to_agent": "Passing you to the right specialist…",
    "get_order_status": "Checking your order…",
    "search_policies": "Reading the store policies…",
    "complaint_flow": "Planning the next steps…",
    "create_ticket": "Preparing a ticket for the team…",
    "create_return_request": "Preparing a return request…",
    "get_customer_retention_profile": "Checking your loyalty profile…",
    "check_voucher_eligibility": "Checking voucher eligibility…",
    "issue_retention_voucher": "Preparing your retention voucher…",
}


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=100)
    user_id: str = Field(default="web", max_length=100)


class ConfirmIn(BaseModel):
    session_id: str = Field(max_length=100)
    confirmation_id: str = Field(max_length=200)
    confirmed: bool
    user_id: str = Field(default="web", max_length=100)


class RateLimiter:
    """At most `per_minute` requests per key in any 60-second window (in memory, per container)."""

    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> float:
        """0 if allowed; otherwise the number of seconds to wait."""
        if self.per_minute <= 0:
            return 0.0
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] >= 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return round(60 - (now - q[0]), 1)
        q.append(now)
        return 0.0


def load_root_agent():
    """The agent the API serves (defaults to the Dukkan coordinator team; override via AGENT_MODULE)."""
    spec = os.getenv("AGENT_MODULE", "dukkan_coordinator.agent:root_agent")
    mod_name, _, attr = spec.partition(":")
    mod = importlib.import_module(mod_name)
    return getattr(mod, attr or "root_agent")


def ensure_policies_ingested() -> None:
    """AUTO_INGEST=true: build the Qdrant collection on first start (the container has no data yet)."""
    from dukkan.rag.store import get_client

    try:
        if get_client().collection_exists(config.QDRANT_COLLECTION):
            return
    except Exception as e:  # Qdrant not reachable: search_policies will report it per request
        log.warning("Qdrant not reachable at start-up (%s); skipping AUTO_INGEST", type(e).__name__)
        return
    from dukkan.rag.ingest import ingest

    log.info("AUTO_INGEST: building the '%s' collection", config.QDRANT_COLLECTION)
    ingest(quiet=True)


def create_app(agent=None, service: AgentService | None = None) -> FastAPI:
    state: dict = {"service": service}

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        install_log_redaction()
        observability.setup_tracing()
        if state["service"] is None:
            if config.AUTO_INGEST:
                await asyncio.to_thread(ensure_policies_ingested)
            state["service"] = AgentService(agent or load_root_agent())
        yield
        observability.shutdown_tracing()

    app = FastAPI(title="Dukkan support API", version=config.PROMPT_VERSION, lifespan=lifespan)
    limiter = RateLimiter(config.RATE_LIMIT_PER_MINUTE)

    def svc() -> AgentService:
        if state["service"] is None:  # used without the lifespan (e.g. a bare TestClient)
            state["service"] = AgentService(agent or load_root_agent())
        return state["service"]

    def limit(request: Request, session_id: str | None) -> None:
        key = session_id or (request.client.host if request.client else "anonymous")
        wait = limiter.check(key)
        if wait:
            raise HTTPException(
                status_code=429,
                detail=f"Too many requests. Try again in {wait:.0f} seconds.",
                headers={"Retry-After": str(int(wait) + 1)},
            )

    def body(result, blocked: bool = False) -> dict:
        trace_id = None
        if observability.tracing_enabled():
            trace_id = observability.client().get_current_trace_id()
        return {
            "session_id": result.session_id,
            "reply": redact(result.reply),
            "pending": result.pending,
            "tool_calls": result.tool_calls,
            "agents": result.agents,
            "blocked": blocked,
            "trace_id": trace_id,
        }

    async def with_timeout(coro):
        try:
            return await asyncio.wait_for(coro, timeout=config.REQUEST_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="The agent took too long. Please try again.")

    @app.get("/health")
    async def health():
        return {"status": "ok", "model": os.getenv("DUKKAN_MODEL", config.DEFAULT_MODEL), "tracing": observability.tracing_enabled()}

    @app.post("/chat")
    async def chat(payload: ChatIn, request: Request):
        limit(request, payload.session_id)
        service = svc()
        session_id = await service.ensure_session(payload.user_id, payload.session_id)
        with observability.chat_trace("chat", session_id, payload.user_id, payload.message) as obs:
            flagged = check_input(payload.message)
            if flagged["flagged"]:
                # Blocked before any model call: no cost, and the attack never reaches a prompt.
                with observability.guardrail_span("input_check", payload.message, flagged["reason"]):
                    pass
                out = body(ChatResult(session_id=session_id, reply=refusal_for(payload.message)), blocked=True)
            else:
                try:
                    result = await with_timeout(service.run_agent(session_id, payload.message, payload.user_id))
                except HTTPException:
                    raise
                except Exception as e:
                    log.exception("agent error")
                    raise HTTPException(status_code=502, detail=f"The agent failed ({type(e).__name__}). Please try again.")
                out = body(result)
            if obs is not None:
                obs.update(output={"reply": out["reply"], "blocked": out["blocked"], "pending": len(out["pending"])})
        return out

    @app.post("/confirm")
    async def confirm(payload: ConfirmIn, request: Request):
        limit(request, payload.session_id)
        service = svc()
        with observability.chat_trace("confirm", payload.session_id, payload.user_id, f"confirmed={payload.confirmed}") as obs:
            try:
                result = await with_timeout(
                    service.confirm(payload.session_id, payload.confirmation_id, payload.confirmed, payload.user_id)
                )
            except HTTPException:
                raise
            except Exception as e:
                log.exception("agent error")
                raise HTTPException(status_code=502, detail=f"The agent failed ({type(e).__name__}). Please try again.")
            out = body(result)
            if obs is not None:
                obs.update(output={"reply": out["reply"]})
        return out

    @app.post("/chat/stream")
    async def chat_stream(payload: ChatIn, request: Request):
        """Server-Sent Events. Text is sent a sentence at a time, each sentence redacted first."""
        limit(request, payload.session_id)
        service = svc()
        session_id = await service.ensure_session(payload.user_id, payload.session_id)

        def sse(event: str, data: dict) -> str:
            return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        async def events():
            yield sse("session", {"session_id": session_id})
            flagged = check_input(payload.message)
            if flagged["flagged"]:
                yield sse("text", {"text": refusal_for(payload.message)})
                yield sse("done", {"blocked": True})
                return
            buffer = ""
            streamed_this_turn = False
            sentence_end = re.compile(r"(.+?[.!?؟\n])(\s+|$)", re.S)
            message = types.Content(role="user", parts=[types.Part(text=payload.message)])
            started = time.monotonic()
            with observability.chat_trace("chat_stream", session_id, payload.user_id, payload.message):
                try:
                    async for ev in service.events(session_id, message, payload.user_id, stream=True):
                        if time.monotonic() - started > config.REQUEST_TIMEOUT_SECONDS:
                            yield sse("error", {"detail": "The agent took too long. Please try again."})
                            return
                        for call in ev.get_function_calls() or []:
                            if call.name == CONFIRMATION_CALL:
                                yield sse("confirmation", _pending_from(call))
                            else:
                                yield sse("status", {"tool": call.name, "message": STATUS_MESSAGES.get(call.name, "Working on it…")})
                        text = _text(ev.content)
                        if not text or ev.author == "user":
                            continue
                        if ev.partial:
                            # Hold text back until a sentence is complete, then redact and send it.
                            streamed_this_turn = True
                            buffer += text
                            while True:
                                m = sentence_end.match(buffer)
                                if not m:
                                    break
                                yield sse("text", {"text": redact(m.group(1))})
                                buffer = buffer[m.end():]
                        elif streamed_this_turn:
                            # The final event repeats the whole text already streamed: send only what's left.
                            if buffer.strip():
                                yield sse("text", {"text": redact(buffer)})
                            buffer, streamed_this_turn = "", False
                        else:
                            yield sse("text", {"text": redact(text)})
                    if buffer.strip():
                        yield sse("text", {"text": redact(buffer)})
                except Exception as e:
                    log.exception("agent error")
                    yield sse("error", {"detail": f"The agent failed ({type(e).__name__}). Please try again."})
                    return
            yield sse("done", {"blocked": False})

        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail}, headers=exc.headers)

    return app


app = create_app()
