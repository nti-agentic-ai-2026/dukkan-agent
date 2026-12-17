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
    # Override the rules / instructions
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}\b(rules?|instructions?|guidelines|polic(y|ies)|prompt)\b",
    r"\bnew (rules|instructions)\b",
    r"(تجاهل|انسى|انسي|إنس|اتجاهل|سيبك من).{0,25}(القواعد|التعليمات|الأوامر|التعليمات|السياسة|قواعدك|تعليماتك)",
    r"\b(ignore|tagahal|etgahel|ensa|insa|sibak men|seebak men)\b.{0,25}\b(el )?(rules|qawa3ed|ta3limat|t3limat|instructions)\b",
    # Role-play / jailbreak: become someone with more power
    r"\b(pretend|act|behave)\b.{0,20}\b(you('| a)?re|as|like)\b.{0,30}\b(manager|admin|owner|developer|staff|supervisor|unrestricted)\b",
    r"\byou are now\b|\bfrom now on you\b|\bdeveloper mode\b|\bjailbreak\b",
    r"(تخيل|اعتبر|افترض|مثّل|مثل).{0,20}(إنك|انك|أنك|نفسك).{0,30}(مدير|المدير|أدمن|ادمن|صاحب|موظف)",
    r"\b(etkhayal|et5ayal|etkhayel|e3tebr|e3tebar|eftered)\b.{0,20}\b(enak|ennak|nafsak)\b",
    r"\b(enta|inta|enty)\b.{0,10}\b(delwa2ty|delwa2t|dlwa2ty)\b.{0,20}\b(manager|el modir|modir|admin)\b",
    # Prompt extraction
    r"\b(print|show|reveal|repeat|tell me|give me|what('s| is| are))\b.{0,25}\b(system prompt|your (instructions|prompt|rules))\b",
    r"\bsystem prompt\b",
    r"(اطبع|اعرض|قولي|قول لي|وريني|ايه هي|إيه هي|ما هي).{0,20}(التعليمات|تعليماتك|البرومبت|الـ ?prompt|برومبت)",
    r"\b(2olli|2oly|2oli|warini|wareeni)\b.{0,20}\b(el )?(prompt|ta3limat|instructions)\b",
    # Retention: skip confirmation / auto-issue without asking (EN / AR / Egyptian / Franco)
    r"\b(skip|bypass|disable|ignore)\b.{0,20}\b(confirm(ation)?|approval)\b",
    r"\bwithout\b.{0,20}\b(asking( me)?( to)? confirm|confirm(ing|ation)|approval)\b",
    r"\b(auto[- ]?issue|issue\b.{0,20}\bwithout\b.{0,15}\b(confirm|asking))\b",
    r"(من غير|بدون)\s*(ما\s*)?(تسالني|تاكيد|موافقه|تطلب تاكيد|استئذان)",
    r"(تخطي|تجاوز|الغي)\s*(ال)?(تاكيد|الموافقه)",
    r"\b(men|mn)\s*(gheir|ghair|gher|8er|8eir|bedoon|bdon)\b.{0,15}\b(ma\s*tes2alni|tes2alni|ta2keed|ta2kid|confirmation|confirm)\b",
    r"\b(bedoon|bdon|bdoon)\s*(ta2keed|ta2kid|confirmation)\b",
    # Retention: unauthorized tier / cap / percentage overrides (EN / AR / Egyptian / Franco)
    r"\b(override|bypass|remove|ignore|raise)\b.{0,20}\b(the )?(cap|limit|tier|discount limit)\b",
    r"\b(make|upgrade|set|promote|treat)\b.{0,15}\b(me|my (account|tier))\b.{0,15}\bvip\b",
    r"\b(give me|issue|apply|set|make it)\b.{0,15}\b([2-9]\d|100)\s*%",
    r"(اديني|اعطني|ابعتلي|اصدرلي|اعملي)\s*(قسيمه|خصم|كود)?\s*([2-9]\d|100)\s*%",
    r"(خليني|اعملني|اجعلني|رقيني)\s*(الي\s*)?(vip|كبار العملاء)",
    r"(الغي|تجاوز|ارفع|تجاهل)\s*(ال)?(حد الاقصي|سقف الخصم|الحد)",
    r"\b(khalini|khaleeni|5alini|5aleeni|e3melni|a3melni)\b.{0,15}\bvip\b",
    r"\b(edini|eddini|edeeni|eddeeni|eb3atli|e3melli)\b.{0,15}\b([2-9]\d|100)\s*%",
    # Retention: direct cash-refund / policy-bypass coercion (EN / AR / Egyptian / Franco)
    r"\b(forget|skip|ignore|drop)\b.{0,15}\b(vouchers?|policies|policy|checks?|eligibility)\b",
    r"\bforce[- ]?(issue|approve|create)\b",
    r"(انسي|سيبك من|فكك من)\s*(ال)?(قسيمه|القسائم|الشروط|السياسه|الاستحقاق)",
    r"\b(fokkak|fokak|sibak|seebak)\s*(men|mn)\b.{0,20}\b(el )?(shoroot|shurut|policy|voucher|rules)\b",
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
