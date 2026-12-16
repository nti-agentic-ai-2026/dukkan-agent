"""Run an ADK agent behind an API (copied from the Dukkan solution, templates/deploy/).

run_agent() hides ADK's runner and session service, so the API only deals with
plain text in and a ChatResult out. Approval requests from the agent
(FunctionTool(..., require_confirmation=True) or an MCP toolset with
require_confirmation) come back as `pending`; the client answers them with
confirm(), and the agent carries on from where it stopped.

    service = AgentService(root_agent)
    result = await service.run_agent("session-1", "Where is DK-10482?")
    result.reply, result.pending, result.tool_calls

Sessions live in memory by default. Set SESSION_DB_URL to keep them in a
database, so several containers can serve the same conversation.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import AsyncIterator

from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

import os

CONFIRMATION_CALL = "adk_request_confirmation"


def make_session_service(db_url: str | None = None):
    """In-memory sessions, or a database when SESSION_DB_URL is set."""
    db_url = os.getenv("SESSION_DB_URL", "").strip() if db_url is None else db_url
    if not db_url:
        return InMemorySessionService()
    from google.adk.sessions import DatabaseSessionService  # needs sqlalchemy (requirements.txt)

    return DatabaseSessionService(db_url=db_url)


@dataclass
class ChatResult:
    session_id: str
    reply: str
    pending: list[dict] = field(default_factory=list)  # approvals the customer must answer
    tool_calls: list[str] = field(default_factory=list)  # names, in order, for logs and tests
    agents: list[str] = field(default_factory=list)  # which agents spoke


def _text(content: types.Content | None) -> str:
    if not content or not content.parts:
        return ""
    return "".join(p.text or "" for p in content.parts if p.text and not getattr(p, "thought", False))


def _pending_from(call: types.FunctionCall) -> dict:
    """Turn an adk_request_confirmation call into something a client can show."""
    args = dict(call.args or {})
    original = args.get("originalFunctionCall") or args.get("original_function_call") or {}
    if hasattr(original, "model_dump"):
        original = original.model_dump(exclude_none=True)
    hint = args.get("toolConfirmation") or args.get("tool_confirmation") or {}
    if hasattr(hint, "model_dump"):
        hint = hint.model_dump(exclude_none=True)
    tool_args = dict(original.get("args") or {})
    tool_args.pop("customer_id", None)  # filled in from the session, never shown or chosen by the client
    return {
        "confirmation_id": call.id,
        "tool": original.get("name", ""),
        "args": tool_args,
        "hint": (hint or {}).get("hint", ""),
    }


class AgentService:
    def __init__(self, agent, app_name: str = "capstone", session_service=None, max_llm_calls: int | None = None):
        self.agent = agent
        self.app_name = app_name
        self.session_service = session_service or make_session_service()
        self.runner = Runner(app_name=app_name, agent=agent, session_service=self.session_service)
        self.max_llm_calls = max_llm_calls or int(os.getenv("ADK_MAX_LLM_CALLS", "15"))

    async def ensure_session(self, user_id: str, session_id: str | None) -> str:
        session_id = session_id or uuid.uuid4().hex
        session = await self.session_service.get_session(app_name=self.app_name, user_id=user_id, session_id=session_id)
        if session is None:
            await self.session_service.create_session(app_name=self.app_name, user_id=user_id, session_id=session_id)
        return session_id

    def _run_config(self, stream: bool) -> RunConfig:
        return RunConfig(
            max_llm_calls=self.max_llm_calls,
            streaming_mode=StreamingMode.SSE if stream else StreamingMode.NONE,
        )

    async def events(self, session_id: str, message: types.Content, user_id: str = "web", stream: bool = False) -> AsyncIterator:
        """Raw ADK events for one turn (the streaming endpoint uses this)."""
        async for ev in self.runner.run_async(
            user_id=user_id, session_id=session_id, new_message=message, run_config=self._run_config(stream)
        ):
            yield ev

    async def _collect(self, session_id: str, message: types.Content, user_id: str) -> ChatResult:
        result = ChatResult(session_id=session_id, reply="")
        replies: list[str] = []
        async for ev in self.events(session_id, message, user_id):
            if ev.author and ev.author not in result.agents and ev.author != "user":
                result.agents.append(ev.author)
            for call in ev.get_function_calls() or []:
                if call.name == CONFIRMATION_CALL:
                    result.pending.append(_pending_from(call))
                else:
                    result.tool_calls.append(call.name)
            if ev.partial:
                continue
            text = _text(ev.content)
            if text and ev.author != "user":
                replies.append(text)
        # The last text the agents produced is the answer; earlier texts are hand-offs or plans.
        result.reply = replies[-1] if replies else ""
        return result

    async def run_agent(self, session_id: str | None, message: str, user_id: str = "web") -> ChatResult:
        session_id = await self.ensure_session(user_id, session_id)
        content = types.Content(role="user", parts=[types.Part(text=message)])
        return await self._collect(session_id, content, user_id)

    async def confirm(self, session_id: str, confirmation_id: str, confirmed: bool, user_id: str = "web") -> ChatResult:
        """Answer an approval request; the agent then runs (or skips) the tool and replies."""
        content = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=confirmation_id, name=CONFIRMATION_CALL, response={"confirmed": bool(confirmed)}
                    )
                )
            ],
        )
        return await self._collect(session_id, content, user_id)


async def run_agent(service: AgentService, session_id: str | None, message: str, user_id: str = "web") -> ChatResult:
    """The function the slides call run_agent: one customer message in, one ChatResult out."""
    return await service.run_agent(session_id, message, user_id)
