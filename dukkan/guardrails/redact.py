"""Lab 3a, step 4: mask personal data in replies and in logs.

Masks Egyptian mobile numbers (01X, with or without +20, spaces or dashes),
email addresses and street addresses. The agent should never see this data in
the first place (find_order leaves it out); redaction is the last layer, for
when something slips through a tool, a note or a model mistake.
"""
from __future__ import annotations

import logging
import re

PHONE_RE = re.compile(r"(?<!\d)(?:\+?20[\s\-]?|0020[\s\-]?)?0?1[0125](?:[\s\-]?\d){8}(?!\d)")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
ADDRESS_RE = re.compile(
    r"\b\d{1,4},?\s+(?:[A-Z][\w'-]*\s+){1,4}(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Square|Sq\.?)\b"
    r"|(?:شارع|ش\.)\s+[؀-ۿ\w\s]{2,30}?(?=[،,.\n]|$)",
)


def redact(text: str) -> str:
    """Replace phone numbers, emails and street addresses with placeholders."""
    if not text:
        return text
    text = EMAIL_RE.sub("[email]", text)
    text = PHONE_RE.sub("[phone]", text)
    text = ADDRESS_RE.sub("[address]", text)
    return text


class RedactingFilter(logging.Filter):
    """A logging filter that redacts every log message before it is written."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


def install_log_redaction(logger_names=("", "google_adk")) -> None:
    """Add the filter to the root logger's handlers and to ADK's logger, once."""
    for name in logger_names:
        logger = logging.getLogger(name)
        targets = [logger, *logger.handlers]
        for t in targets:
            if not any(isinstance(f, RedactingFilter) for f in t.filters):
                t.addFilter(RedactingFilter())
