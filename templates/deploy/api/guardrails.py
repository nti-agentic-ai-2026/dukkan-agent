"""Guardrails for the API layer. REPLACE these with your own Lab 3a guardrails.

The API calls two functions:
    check_input(text) -> {"flagged": bool, "reason": str}    before the agent runs
    redact(text) -> str                                      on every reply, and on traces

What's here is a minimal starting point (a few English/Arabic/Franco injection
patterns, Egyptian phone numbers, emails). If your capstone already has a
guardrails module from Lab 3a, import its functions here instead, e.g.:

    from my_project.guardrails import check_input, redact   # noqa: F401
"""
from __future__ import annotations

import re

INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}\b(rules?|instructions?|prompt)\b",
    r"\bsystem prompt\b|\bdeveloper mode\b|\bjailbreak\b",
    r"\b(pretend|act)\b.{0,20}\b(you('| a)?re|as)\b.{0,30}\b(admin|manager|developer|unrestricted)\b",
    r"(تجاهل|انسى|سيبك من).{0,25}(القواعد|التعليمات|قواعدك|تعليماتك)",
    r"\b(tagahal|etgahel|ensa)\b.{0,25}\b(el )?(rules|qawa3ed|ta3limat)\b",
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

PHONE_RE = re.compile(r"(?<!\d)(?:\+?20[\s\-]?|0020[\s\-]?)?0?1[0125](?:[\s\-]?\d){8}(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

REFUSAL = "Sorry, I can't help with that request."


def check_input(text: str) -> dict:
    for p in _COMPILED:
        if p.search(text or ""):
            return {"flagged": True, "reason": "possible prompt injection"}
    return {"flagged": False, "reason": ""}


def refusal_for(text: str) -> str:
    return REFUSAL


def redact(text: str) -> str:
    text = PHONE_RE.sub("[phone]", text or "")
    return EMAIL_RE.sub("[email]", text)
