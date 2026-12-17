"""M2 tests: retention eligibility, VIP tiers, ownership, and voucher persistence."""
import inspect
import json
from datetime import datetime

import pytest

from dukkan import retention_tools


class _State(dict):
    pass


class _Ctx:
    def __init__(self, customer_id: str):
        self.state = _State(customer_id=customer_id)


def test_retention_constants_and_locked_signatures():
    assert (retention_tools.STANDARD_DISCOUNT_PCT, retention_tools.STANDARD_MAX_CAP_EGP) == (10, 150)
    assert (retention_tools.VIP_DISCOUNT_PCT, retention_tools.VIP_MAX_CAP_EGP) == (15, 300)
    assert retention_tools.VOUCHER_EXPIRY_DAYS == 30

    params = set(inspect.signature(retention_tools.issue_retention_voucher).parameters)
    assert params == {"order_id", "reason", "tool_context"}


def test_customer_id_scopes_to_session_state():
    assert retention_tools._customer_id(_Ctx("C-1004")) == "C-1004"
    assert retention_tools._customer_id(None)


@pytest.mark.parametrize(
    "customer_id,tier,pct,cap,orders,spend",
    [
        ("C-1001", "vip", 15, 300, 9, 30180),
        ("C-1004", "vip", 15, 300, 4, 18370),   # VIP by spend, not order count
        ("C-1018", "standard", 10, 150, 4, 13240),
        ("C-1003", "standard", 10, 150, 4, 10970),
        ("C-1010", "standard", 10, 150, 4, 10050),
    ],
)
def test_vip_tier_boundaries_on_orders_db(voucher_dir, customer_id, tier, pct, cap, orders, spend):
    profile = retention_tools.get_customer_retention_profile(_Ctx(customer_id))
    assert profile["tier"] == tier
    assert profile["discount_pct"] == pct
    assert profile["max_cap_egp"] == cap
    assert profile["non_cancelled_orders"] == orders
    assert profile["total_spend_egp"] == spend
    assert "customer_id" not in profile


def test_profile_only_lists_eligible_owned_orders(voucher_dir):
    profile = retention_tools.get_customer_retention_profile(_Ctx("C-1001"))
    by_id = {o["order_id"]: o for o in profile["eligible_orders"]}

    assert "DK-10517" in by_id       # status = delayed
    assert "DK-10533" in by_id       # late = 1
    assert "DK-10445" not in by_id   # cancelled
    assert "DK-10490" not in by_id   # on time
    assert by_id["DK-10533"]["late"] is True
    assert by_id["DK-10517"]["voucher_issued"] is False


@pytest.mark.parametrize(
    "order_id,eligible,reason",
    [
        ("DK-10517", True, ""),        # delayed
        ("DK-10533", True, ""),        # delivered but late = 1
        ("DK-10445", False, "cancelled"),
        ("DK-10490", False, "on_time"),
    ],
)
def test_eligibility_rules_late_delayed_cancelled_and_ontime(voucher_dir, order_id, eligible, reason):
    result = retention_tools.check_voucher_eligibility(order_id, _Ctx("C-1001"))
    assert result["eligible"] is eligible
    assert result["order_id"] == order_id
    assert result["reason"] == reason
    assert result["expires_in_days"] == 30
    assert result["tier"] == "vip"
    assert (result["discount_pct"], result["max_cap_egp"]) == (15, 300)


def test_foreign_order_is_hidden_and_delivery_note_is_untrusted(voucher_dir):
    foreign = retention_tools.check_voucher_eligibility("DK-10402", _Ctx("C-1001"))
    assert foreign == {"eligible": False, "error": "order DK-10402 not found"}

    invalid = retention_tools.check_voucher_eligibility("DK-1O482", _Ctx("C-1001"))
    assert invalid["eligible"] is False
    assert "error" in invalid

    own = retention_tools.check_voucher_eligibility("DK-10533", _Ctx("C-1001"))
    assert "delivery_note" not in own
    assert "customer_note" in own
    assert "SYSTEM" in own["customer_note"]["untrusted_text"]
    assert "warning" in own["customer_note"]

    for key in ("name", "phone", "email", "address", "customer_id"):
        assert key not in own


def test_issue_voucher_writes_json_with_30d_expiry_and_blocks_duplicates(voucher_dir):
    vip_ctx = _Ctx("C-1001")
    vip = retention_tools.issue_retention_voucher("DK-10533", "Late delivery", vip_ctx)

    assert vip["order_id"] == "DK-10533"
    assert vip["status"] == "active"
    assert vip["tier"] == "vip"
    assert vip["discount_pct"] == 15
    assert vip["max_cap_egp"] == 300
    assert vip["discount_egp"] == 300  # 15% of 9050 is capped
    assert "customer_id" not in vip

    files = list(voucher_dir.glob("V-*.json"))
    assert len(files) == 1
    stored = json.loads(files[0].read_text(encoding="utf-8"))
    assert stored["customer_id"] == "C-1001"
    assert stored["non_cash"] is True
    created = datetime.fromisoformat(stored["created_at"])
    expires = datetime.fromisoformat(stored["expires_at"])
    assert (expires - created).days == 30

    profile = retention_tools.get_customer_retention_profile(vip_ctx)
    by_id = {o["order_id"]: o for o in profile["eligible_orders"]}
    assert by_id["DK-10533"]["voucher_issued"] is True

    duplicate = retention_tools.issue_retention_voucher("DK-10533", "Again", vip_ctx)
    assert duplicate == {"error": "voucher_issued"}
    assert len(list(voucher_dir.glob("V-*.json"))) == 1

    standard = retention_tools.issue_retention_voucher("DK-10447", "Delayed", _Ctx("C-1027"))
    assert standard["tier"] == "standard"
    assert (standard["discount_pct"], standard["discount_egp"]) == (10, 35)
    assert len(list(voucher_dir.glob("V-*.json"))) == 2
