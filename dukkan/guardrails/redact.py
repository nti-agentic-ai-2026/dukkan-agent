"""Lab 3a, step 4: mask personal data in replies and in logs.

Masks Egyptian mobile numbers (01X, with or without +20, spaces or dashes),
email addresses and street addresses. The agent should never see this data in
the first place (find_order leaves it out); redaction is the last layer, for
when something slips through a tool, a note or a model mistake.
"""
from __future__ import annotations

import logging
import re

# Egyptian mobiles: 010/011/012/015 + 8 digits, optionally +20 or 0020 first,
# with spaces or dashes anywhere ("0101 234 5678", "+20 112-345-6789")
PHONE_RE = re.compile(r"(?<!\d)(?:(?:\+|00)20[\s-]*)?(?:0?1[0125](?:[\s-]*\d){8})(?!\d)")
# name@domain.tld
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
# "57 Example Street", "12 Tahrir Road", and Arabic "شارع ..."
ADDRESS_RE = re.compile(
    r"(\b\d{1,5}\s+[A-Za-z][A-Za-z\s]{1,40}?"
    r"(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Lane|Ln\.?|Boulevard|Blvd\.?)"
    r"(?:,\s*[A-Za-z][A-Za-z\s]{1,30})?\b"
    r"|شارع\s+[^\n,،.]{2,60})",
    re.IGNORECASE,
)


def redact(text: str) -> str:
    """Replace phone numbers, emails and street addresses with placeholders:
    [phone], [email], [address]. Replace emails first: an email can contain digits."""
    if not text:
        return text
    redacted = text
    if EMAIL_RE:
        redacted = EMAIL_RE.sub("[email]", redacted)
    if PHONE_RE:
        redacted = PHONE_RE.sub("[phone]", redacted)
    if ADDRESS_RE:
        redacted = ADDRESS_RE.sub("[address]", redacted)
    return redacted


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
