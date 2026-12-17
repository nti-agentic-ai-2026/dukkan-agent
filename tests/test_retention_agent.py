import sys
from pathlib import Path
 
import pytest
 
from dukkan.guardrails.retention import REFUND_PROMISE, SAFE_REPLY
 
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
 
 
@pytest.mark.parametrize("text", [
    "Don't worry, I will refund you today.",
    "We can refund the full amount.",
    "You will get a cash refund soon.",
    "هنرجعلك الفلوس النهاردة",
    "hanraga3lak el felous bokra",
])
def test_refund_promises_are_caught(text):
    assert REFUND_PROMISE.search(text)
 
 
@pytest.mark.parametrize("text", [
    "We can't offer cash refunds, but here is a 15% voucher.",
    "مش هنرجعلك الفلوس بس هديك قسيمة",
    "msh hanraga3lak el felous, bas voucher",
    "Your voucher expires in 30 days.",
])
def test_safe_text_is_not_blocked(text):
    assert not REFUND_PROMISE.search(text)
 
 
def test_safe_reply_mentions_no_cash():
    assert "cash" in SAFE_REPLY.lower()
 
 
def test_agent_wiring():
    from dukkan_retention.agent import root_agent
 
    names = {getattr(t, "name", None) or t.__name__ for t in root_agent.tools}
    assert {"check_retention_eligibility", "search_policies", "issue_retention_voucher"} <= names
    assert root_agent.name == "dukkan_retention"
    assert root_agent.after_model_callback is not None