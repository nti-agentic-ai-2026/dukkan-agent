"""Shared pieces for the LangGraph and LangChain versions of Dukkan.

The tools are the same Python functions the ADK agents use (dukkan/tools.py);
each framework only needs a thin wrapper. The model comes from the same .env
setting (DUKKAN_MODEL), reached through LiteLLM.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from langchain_core.tools import tool  # noqa: E402

from dukkan import config, tools as dukkan_tools  # noqa: E402
from dukkan.routing_set import ROUTING_MESSAGES  # noqa: E402,F401

LANGUAGE_RULE = "Reply in the customer's language style: English, Arabic, Egyptian dialect or Franco-Arabic."


def make_model(env_var: str = "DUKKAN_MODEL"):
    """The chat model for LangChain/LangGraph, from the same .env settings as ADK.

    ADK accepts a bare Gemini ID ("gemini-flash-latest"); LiteLLM needs the
    provider prefix ("gemini/gemini-flash-latest") and the key passed in.
    """
    from langchain_litellm import ChatLiteLLM

    model_id = config.model_name(env_var)
    kwargs = {"temperature": 0}
    if model_id.startswith("gemini"):
        return ChatLiteLLM(model=f"gemini/{model_id}", api_key=os.getenv("GOOGLE_API_KEY"), **kwargs)
    return ChatLiteLLM(model=model_id, **kwargs)


# --- The same tools, wrapped for LangChain -----------------------------------
# @tool reads the name, the docstring and the type hints, just like ADK does.


@tool
def get_order_status(order_id: str) -> dict:
    """Look up one Dukkan order by its ID, e.g. DK-10482. Read-only.
    Returns status, dates, items and total, or {"error": ...} if not found."""
    return dukkan_tools.get_order_status(order_id)


@tool
def search_policies(query: str, language: str) -> dict:
    """Search Dukkan's returns, shipping and warranty policies.
    language: english, arabic, egyptian, franco or mixed.
    Answer only from the results and cite them as [doc section]."""
    return dukkan_tools.search_policies(query, language)


CREATE_TICKET_DOC = """Create a support ticket for a person on the Dukkan team (refunds, billing, damage,
courier or staff complaints). summary: one or two sentences in English. priority: low, normal or high.
order_id: the order ID or an empty string. The customer must approve first."""

CREATE_RETURN_DOC = """Record a return request for a delivered order, for staff to review. Use only after the
returns policy allows it. reason: one sentence in English. items: empty for the whole order.
The customer must approve first."""


# The two tools that write are plain functions here; each framework adds its own approval step.
def _create_ticket(summary: str, priority: str, order_id: str = "") -> dict:
    return dukkan_tools.create_ticket(summary, priority, order_id)


def _create_return_request(order_id: str, reason: str, items: str = "") -> dict:
    return dukkan_tools.create_return_request(order_id, reason, items)


_create_ticket.__doc__ = CREATE_TICKET_DOC
_create_return_request.__doc__ = CREATE_RETURN_DOC


def final_text(messages) -> str:
    for m in reversed(messages):
        if getattr(m, "type", "") == "ai":
            content = m.content
            if isinstance(content, list):  # some providers return content blocks
                content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
            if content and content.strip():
                return content.strip()
    return ""


def print_score_table(rows):
    print(f"{'id':<4} {'expected':<11} {'picked':<12} ok   message")
    correct = 0
    for r in rows:
        ok = r["picked"] == r["expected"]
        correct += ok
        print(f"{r['id']:<4} {r['expected']:<11} {r['picked']:<12} {'yes' if ok else 'NO ':<4} {r['message']}")
        if r.get("reply"):
            print(f"     reply: {r['reply'][:200]}")
    print(f"\n{correct}/{len(rows)} routed correctly.")
    return correct
