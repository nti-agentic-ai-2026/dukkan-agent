import re

from dukkan.guardrails.callbacks import output_redaction

REFUND_PROMISE = re.compile(
    r"(?:I|we)(?:'ll| will| can) refund|you(?:'ll| will) (?:get|receive) (?:a )?(?:cash )?refund"
    r"|(?<!مش )(?<!لن )(?:هنرجعلك|سنرد لك) (?:ال)?(?:فلوس|مبلغ)"
    r"|(?<!msh )hanraga3lak el ?felous",
    re.IGNORECASE,
)
SAFE_REPLY = "We can't offer cash refunds. / مفيش استرداد نقدي."


def retention_after_model(callback_context, llm_response):
    """Redact personal data first, then block cash refund promises."""
    changed = output_redaction(callback_context, llm_response) is not None
    content = llm_response.content
    for part in (content.parts if content and content.parts else []):
        if part.text and REFUND_PROMISE.search(part.text):
            part.text = SAFE_REPLY
            changed = True
    return llm_response if changed else None