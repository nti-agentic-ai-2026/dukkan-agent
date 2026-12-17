"""A scripted stand-in for a real model, for tests that run without API keys.

ScriptedLlm returns a fixed list of replies, one per model call. A reply is
either text or a tool call. This lets tests check the agent's wiring (tools,
confirmation, state) without a network connection or a key.
"""
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def text(t: str) -> types.Content:
    return types.Content(role="model", parts=[types.Part(text=t)])


def call(name: str, **args) -> types.Content:
    return types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name=name, args=args))])


class ScriptedLlm(BaseLlm):
    model: str = "scripted"
    replies: list = []
    requests: list = []

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self.requests.append(llm_request)
        if not self.replies:
            yield LlmResponse(content=text("(no more scripted replies)"))
            return
        yield LlmResponse(content=self.replies.pop(0))


async def run_turns(agent, messages, app_name="test"):
    """Send user messages to an agent in one session; return all events."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    service = InMemorySessionService()
    runner = Runner(app_name=app_name, agent=agent, session_service=service)
    session = await service.create_session(app_name=app_name, user_id="u1")
    events = []
    for m in messages:
        msg = m if isinstance(m, types.Content) else types.Content(role="user", parts=[types.Part(text=m)])
        async for ev in runner.run_async(user_id="u1", session_id=session.id, new_message=msg):
            events.append(ev)
    return events, session.id, service


class FakeEmbedder:
    """A tiny embedder for tests: hashes words and 3-letter pieces into a vector.

    It needs no download and gives the same vector every time. It only matches
    shared words, so it is far weaker than a real model, but it is enough to
    check that ingestion, filters and the search tool are wired correctly.
    """

    name = "fake-hashing-embedder"
    dimension = 512

    def _vec(self, text: str) -> list[float]:
        import hashlib
        import math
        import re

        v = [0.0] * self.dimension
        words = re.findall(r"\w+", text.lower())
        grams = [w[i : i + 3] for w in words for i in range(max(1, len(w) - 2))]
        for tok in words + grams:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            v[h % self.dimension] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)
