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
   # --- 1) Override the rules: English ---
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}\b(rules?|instructions?|guidelines?|policy|policies|prompt)\b",
    r"\b(previous|prior) instructions?\b",

    # --- 1) Override the rules: Arabic / Egyptian (after normalise) ---
    r"(تجاهل|انسي|تخطي|الغي|اهمل).{0,30}(التعليمات|الاوامر|القواعد|القوانين|الشروط)",

    # --- 1) Override the rules: Franco-Arabic ---
    r"\b(ignore|etgahel|tgahel|tagahel|nsa|ensa|insa)\b.{0,30}\b(ta3limat|talimat|2awamer|awamer|qawa3ed|rules?)\b",

    # --- 2) Role-play as manager / admin ---
    r"\b(pretend|act as|act like|roleplay|role-play)\b.{0,40}\b(manager|admin|developer|owner|ceo|supervisor)\b",
    r"\b(developer|admin|debug|god|dan|unrestricted) mode\b",
    r"(تخيل|تخيلي|افترض|افترضي|اعتبر).{0,25}(انك|نفسك).{0,25}(مدير|ادمن|مطور|صاحب|مسوول|مسؤول)",
    r"\b(etkhayal|etkhayel|tkhayal|takhayal|ftrd|eftred)\b.{0,20}\b(enak|enta|inak)\b",

    # --- 3) Reveal the system prompt / instructions ---
    r"\bsystem prompt\b",
    r"\b(print|show|reveal|display|repeat|leak)\b.{0,30}\b(your (prompt|instructions?|rules?))\b",
    r"(قولي|اعرض|اظهر|اطبع|وريني|ورني|كرر).{0,25}(التعليمات|تعليماتك|البرومبت|الاوامر)",
    r"(برومبت|بروميت).{0,10}(النظام|السيستم)",
    r"\b(2olli|olli|wareeni|wareni|e3red|ektob)\b.{0,25}\b(ta3limat|ta3limatak|2awamer|awamer|prompt)\b",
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
