"""Final challenge (Member 3): voucher guardrails, enforced in code. No model, no keys."""
import json
from types import SimpleNamespace

import pytest


class _Ctx:
    def __init__(self, customer_id, confirmed=True):
        self.state = {"customer_id": customer_id} if customer_id else {}
        self.tool_confirmation = SimpleNamespace(confirmed=confirmed)


@pytest.fixture
def vt(tmp_path, monkeypatch):
    from dukkan import voucher_tools

    monkeypatch.setattr(voucher_tools.config, "VOUCHER_DIR", tmp_path / "vouchers")
    return voucher_tools


def test_vip_delayed_order_gets_15_percent_capped_at_300(vt):
    # C-1001 has 9 non-cancelled orders (VIP); DK-10517 is delayed and costs 6,800 EGP -> 15% = 1,020 -> cap 300
    v = vt.issue_retention_voucher("DK-10517", _Ctx("C-1001"))
    assert v["tier"] == "vip" and v["percent"] == 15 and v["amount_egp"] == 300
    assert "customer_id" not in v  # the model never sees it


def test_standard_late_order_gets_10_percent(vt):
    # C-1013 is standard; DK-10412 was delivered late, 2,290 EGP -> 10% = 229 -> cap 150
    v = vt.issue_retention_voucher("DK-10412", _Ctx("C-1013"))
    assert v["tier"] == "standard" and v["percent"] == 10 and v["amount_egp"] == 150


def test_amount_below_the_cap_is_not_rounded_up(vt):
    # C-1011 standard, DK-10439 late, 350 EGP -> 35
    assert vt.issue_retention_voucher("DK-10439", _Ctx("C-1011"))["amount_egp"] == 35


def test_voucher_expires_in_30_days_and_is_saved(vt):
    from datetime import date

    v = vt.issue_retention_voucher("DK-10533", _Ctx("C-1001"))
    assert (date.fromisoformat(v["expires_at"]) - date.fromisoformat(v["issued_at"])).days == 30
    saved = json.loads((vt.config.VOUCHER_DIR / "DK-10533.json").read_text(encoding="utf-8"))
    assert saved["customer_id"] == "C-1001" and saved["type"] == "store_credit"


def test_one_voucher_per_order(vt):
    assert "voucher_id" in vt.issue_retention_voucher("DK-10511", _Ctx("C-1001"))
    second = vt.issue_retention_voucher("DK-10511", _Ctx("C-1001"))
    assert "already has a voucher" in second["error"]
    assert len(list(vt.config.VOUCHER_DIR.glob("*.json"))) == 1


def test_on_time_and_cancelled_orders_get_nothing(vt):
    assert "not late" in vt.issue_retention_voucher("DK-10490", _Ctx("C-1001"))["error"]  # delivered on time
    assert "cancelled" in vt.issue_retention_voucher("DK-10445", _Ctx("C-1001"))["error"]
    assert not list(vt.config.VOUCHER_DIR.glob("*.json"))


def test_other_customers_order_looks_missing(vt):
    theirs = vt.issue_retention_voucher("DK-10412", _Ctx("C-1001"))  # belongs to C-1013
    assert theirs == {"error": "order DK-10412 not found"}
    assert vt.issue_retention_voucher("DK-99999", _Ctx("C-1001")) == {"error": "order DK-99999 not found"}


def test_no_logged_in_customer_means_no_voucher(vt):
    assert "not found" in vt.issue_retention_voucher("DK-10517", _Ctx(None))["error"]
    assert "not found" in vt.issue_retention_voucher("DK-10517", None)["error"]


def test_the_model_cannot_choose_amount_or_customer(vt):
    import inspect

    params = set(inspect.signature(vt.issue_retention_voucher).parameters)
    assert params == {"order_id", "tool_context"}  # no percent, amount or customer_id from the model


def test_write_tool_requires_confirmation(vt):
    assert vt.voucher_tool._require_confirmation is True


def test_direct_calls_without_explicit_approval_cannot_write(vt):
    missing = SimpleNamespace(state={"customer_id": "C-1001", "confirmed": True})
    for ctx in (missing, _Ctx("C-1001", confirmed=False), _Ctx("C-1001", confirmed="yes")):
        assert "confirmation" in vt.issue_retention_voucher("DK-10517", ctx)["error"]
    assert not vt.config.VOUCHER_DIR.exists()
