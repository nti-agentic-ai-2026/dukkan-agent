"""Dukkan Loyalty, Promotions & Retention ADK agent (M4).

Loads its system prompt from `agents/dukkan_retention/prompts/<version>.md`
(selectable via `RETENTION_PROMPT_VERSION`, defaulting to `v1`) and appends
`SECURITY_RULES` in code so prompt iterations cannot drop security guardrails.
"""
from __future__ import annotations

import os
from pathlib import Path

from google.adk import Agent
from google.adk.tools import FunctionTool
from google.genai import types

from dukkan.config import get_model
from dukkan.guardrails import attach_guardrails
from dukkan.guardrails.prompt import SECURITY_RULES
from dukkan.retention_tools import (
    check_voucher_eligibility,
    get_customer_retention_profile,
    issue_retention_voucher,
)
from dukkan.tools import search_policies

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
HAND_BACK_RULE = (
    "\nIf the customer asks about something outside loyalty, promos or retention vouchers, "
    "transfer back to dukkan_coordinator."
)


def load_prompt(version: str | None = None) -> str:
    """Load the versioned retention prompt text from `prompts/<version>.md`."""
    raw = version if version is not None else os.getenv("RETENTION_PROMPT_VERSION", "v1")
    ver = raw.strip() or "v1"
    path = PROMPTS_DIR / f"{ver}.md"
    if not path.is_file():
        raise FileNotFoundError(f"Retention prompt version '{ver}' not found at {path}")
    return path.read_text(encoding="utf-8").strip()


def build_retention_agent(
    model=None,
    *,
    name: str = "dukkan_retention",
    as_specialist: bool = False,
    prompt_version: str | None = None,
) -> Agent:
    """Build the retention agent (standalone root_agent or coordinator sub_agent)."""
    instruction = load_prompt(prompt_version)
    if as_specialist:
        instruction += HAND_BACK_RULE
    instruction += "\n\n" + SECURITY_RULES

    return Agent(
        name=name,
        model=model or get_model("SPECIALIST_MODEL"),
        description=(
            "Handles customer loyalty tiers (VIP/Standard), promotion policy questions, "
            "and retention discount vouchers for late or delayed orders."
        ),
        instruction=instruction,
        tools=[
            get_customer_retention_profile,
            check_voucher_eligibility,
            search_policies,
            FunctionTool(issue_retention_voucher, require_confirmation=True),
        ],
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


root_agent = attach_guardrails(build_retention_agent())
