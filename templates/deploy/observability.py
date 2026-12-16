"""Send your agent's traces to Langfuse (template from the Dukkan solution, templates/deploy/).

api/main.py imports this module and calls setup_tracing() once at start-up.
With LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY in .env, every model call,
tool call and agent hand-off becomes a span in Langfuse, with latency, tokens
and cost. Without keys, tracing is simply off and the API still works.

Two things happen before a span leaves the process:
- personal data is masked with redact() from api/guardrails.py, in every
  string attribute;
- each trace is tagged with TEAM_NAME and PROMPT_VERSION (see chat_trace()).

Follows the ADK and Langfuse integration guides:
https://adk.dev/integrations/langfuse/ and
https://langfuse.com/integrations/frameworks/google-adk
"""
from __future__ import annotations

import logging
import os
from contextlib import contextmanager, nullcontext
from typing import Optional

from api.guardrails import redact


class config:
    TEAM_NAME = os.getenv("TEAM_NAME", "capstone").strip()
    PROMPT_VERSION = os.getenv("PROMPT_VERSION", "v1").strip()

log = logging.getLogger("capstone.tracing")

_client = None  # the Langfuse client, once setup_tracing() has run with keys


def _mask_value(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, (list, tuple)) and value and all(isinstance(v, str) for v in value):
        return [redact(v) for v in value]
    return value


def mask_spans(*, params):
    """mask_otel_spans hook: redact personal data in every string attribute of every span."""
    from langfuse.types import MaskOtelSpansResult, OtelSpanPatch

    patches = {}
    for identifier, span in params.spans.items():
        changed = {}
        for key, value in span.attributes.items():
            clean = _mask_value(value)
            if clean != value:
                changed[key] = clean
        if changed:
            patches[identifier] = OtelSpanPatch(set_attributes=changed)
    return MaskOtelSpansResult(span_patches=patches)


def mask_data(*, data, **kwargs):
    """mask hook for Langfuse's own observations (the chat span the API opens)."""
    if isinstance(data, str):
        return redact(data)
    if isinstance(data, dict):
        return {k: mask_data(data=v) for k, v in data.items()}
    if isinstance(data, list):
        return [mask_data(data=v) for v in data]
    return data


def tracing_enabled() -> bool:
    return _client is not None


def setup_tracing(span_exporter=None) -> bool:
    """Create the Langfuse client and instrument ADK. Returns True if tracing is on.

    span_exporter is for tests: spans go to it instead of Langfuse's servers.
    """
    global _client
    if _client is not None:
        return True
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    if not (public_key and secret_key) and span_exporter is None:
        log.info("Tracing off: LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are not set.")
        return False

    from langfuse import Langfuse
    from openinference.instrumentation.google_adk import GoogleADKInstrumentor

    _client = Langfuse(
        public_key=public_key or "pk-test",
        secret_key=secret_key or "sk-test",
        base_url=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com").strip(),
        environment=os.getenv("LANGFUSE_TRACING_ENVIRONMENT", "development").strip() or None,
        release=config.PROMPT_VERSION,
        mask=mask_data,
        mask_otel_spans=mask_spans,
        span_exporter=span_exporter,
    )
    GoogleADKInstrumentor().instrument()  # every model call and tool call is now a span
    log.info("Tracing on: sending spans to %s", os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com"))
    return True


def shutdown_tracing() -> None:
    """Flush what is queued and stop instrumenting (call on shutdown, and in tests)."""
    global _client
    if _client is None:
        return
    from openinference.instrumentation.google_adk import GoogleADKInstrumentor

    try:
        _client.flush()
    finally:
        GoogleADKInstrumentor().uninstrument()
        _client = None


@contextmanager
def chat_trace(name: str, session_id: str, user_id: str, message: str):
    """Group one API request into one trace, tagged with team and prompt version.

    Yields the root observation (or None when tracing is off), so the caller can
    record the final reply with obs.update(output=...).
    """
    if _client is None:
        yield None
        return
    from langfuse import propagate_attributes

    with propagate_attributes(
        session_id=session_id,
        user_id=user_id,
        tags=[f"team:{config.TEAM_NAME}", f"prompt:{config.PROMPT_VERSION}"],
        version=config.PROMPT_VERSION,
        trace_name=name,
    ):
        with _client.start_as_current_observation(name=name, as_type="agent", input={"message": message}) as obs:
            yield obs


def guardrail_span(name: str, message: str, reason: str):
    """Record a guardrail that blocked a request, as its own observation in the current trace."""
    if _client is None:
        return nullcontext()
    return _client.start_as_current_observation(
        name=name, as_type="guardrail", input={"message": message}, output={"blocked": True, "reason": reason}
    )


def client() -> Optional[object]:
    return _client
