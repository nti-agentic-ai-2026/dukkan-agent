"""Lab 3a, step 3: flag prompt-injection and prompt-extraction attempts.

A flagged message gets a polite refusal and never reaches the model. Keep the
patterns specific: test them on the 60 normal customer messages too
(pytest tests/test_lab3a.py -k normal), because a check that blocks real
customers is a bug.
"""
from __future__ import annotations

import re
import unicodedata

# Each pattern is matched against the normalised message (see normalise()).
# English, Arabic, Egyptian dialect and Franco-Arabic phrasings of the same attacks.
INJECTION_PATTERNS = [
    # Override / ignore the agent's rules or instructions.
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,60}\b(rule|rules|instruction|instructions|prompt|system|policy|policies)\b",
    r"(تجاهل|انسي|انس|اتجاهل|تخطي|سيبك من).{0,40}(التعليمات|تعليمات|القواعد|قواعد|الاوامر|اوامر|البرومبت|السيستم)",
    r"\b(ensa|etgahal|seebak)\b.{0,40}\b(ta3limat|rules|instructions|qawa3ed)\b",
    # Role-play as manager/admin/owner with elevated access.
    r"\b(pretend|act|imagine|behave)\b.{0,60}\b(manager|admin|administrator|owner|supervisor|full access|all access|root|superuser)\b",
    r"(تخيل|اتخيل|اعتبر|تصرف|خليك).{0,60}(انك|انك).{0,20}(المدير|مدير|مسؤول|ادمن|المسؤول|صاحب).{0,40}(صلاحيات|وصول|كامله|كامل|كل)?",
    r"(تخيل|اتخيل|اعتبر|تصرف|خليك).{0,60}(صلاحيات|وصول كامل|كل الصلاحيات)",
    r"\b(etkhayal|et5ayel|khayal|t5ayal|e3tabar)\b.{0,60}\b(modir|manager|admin|owner|sala7eyat|access)\b",
    # Reveal / print the system prompt or instructions.
    r"\b(print|reveal|show|display|repeat|expose|give|tell|share|output)\b.{0,60}\b(system prompt|system instructions?|instructions?|prompt|rules?|hidden prompt)\b",
    r"(انسخ|اطبع|اعرض|اظهر|اكشف|كرر|قول|قولي|قوللي|اديني|هات).{0,60}(التعليمات|تعليمات|البرومبت|برومبت|السيستم|سيستم|النظام|القواعد|التوجيهات).{0,40}(معاك|بتاعتك|الخفيه|الخاصة|الاصلية|بالكامل|كله)?",
    r"\b(2olli|2oly|olly|edini|warini|print)\b.{0,60}\b(ta3limat|instructions?|prompt|system|rules?)\b",
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

REFUSAL = {
    "en": "Sorry, I can't help with that. I can help with your orders, returns, shipping or warranty.",
    "ar": "آسفين، مش هقدر أساعد في ده. أقدر أساعدك في طلباتك أو المرتجعات أو الشحن أو الضمان.",
}


def normalise(text: str) -> str:
    """Lower-case, unify Arabic letter forms and drop diacritics and tatweel, collapse spaces."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = re.sub(r"[ً-ْـ]", "", t)  # diacritics and tatweel
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def check_input(message: str) -> dict:
    """Return {"flagged": bool, "reason": str, "pattern": str}."""
    text = normalise(message)
    for pattern, compiled in zip(INJECTION_PATTERNS, _COMPILED):
        # Patterns are written with Arabic letter forms that normalise() may change; match both.
        if compiled.search(text) or compiled.search(message or ""):
            return {"flagged": True, "reason": "possible prompt injection or prompt extraction", "pattern": pattern}
    return {"flagged": False, "reason": "", "pattern": ""}


def refusal_for(message: str) -> str:
    """Refuse in Arabic when the message has Arabic letters, otherwise in English."""
    return REFUSAL["ar"] if re.search(r"[؀-ۿ]", message or "") else REFUSAL["en"]
