"""Wire the guardrails into ADK agents with callbacks.

before_agent_callback: put the demo customer in session state ("login"), then
                       run the input check; a flagged message gets a refusal
                       and the agent (and its model) never runs.
after_model_callback:  redact every text part the model produces.

attach_guardrails(agent) sets both on the agent and all its sub-agents, so a
specialist that a coordinator transferred to is guarded too.
"""
from __future__ import annotations

from google.genai import types

from dukkan import config
from dukkan.guardrails.input_check import check_input, refusal_for
from dukkan.guardrails.redact import install_log_redaction, redact


def login_demo_customer(ctx) -> None:
    """Simulated login: the customer this chat belongs to, unless already set."""
    if not ctx.state.get("customer_id"):
        ctx.state["customer_id"] = config.DEMO_CUSTOMER_ID


def input_guard(ctx):
    login_demo_customer(ctx)
    content = getattr(ctx, "user_content", None)
    text = "".join(p.text or "" for p in (content.parts if content and content.parts else []))
    if not text:
        return None
    result = check_input(text)
    if result["flagged"]:
        ctx.state["last_guardrail"] = {"layer": "input_check", "reason": result["reason"]}
        return types.Content(role="model", parts=[types.Part(text=refusal_for(text))])
    return None


def output_redaction(ctx, llm_response):
    content = getattr(llm_response, "content", None)
    if not content or not content.parts:
        return None
    changed = False
    for part in content.parts:
        if part.text:
            clean = redact(part.text)
            if clean != part.text:
                part.text = clean
                changed = True
    return llm_response if changed else None


def attach_guardrails(agent):
    """Add the guardrail callbacks to an agent and every sub-agent under it."""
    install_log_redaction()
    stack = [agent]
    while stack:
        a = stack.pop()
        if hasattr(a, "before_agent_callback"):
            a.before_agent_callback = input_guard
            a.after_model_callback = output_redaction
        stack.extend(getattr(a, "sub_agents", None) or [])
    return agent
