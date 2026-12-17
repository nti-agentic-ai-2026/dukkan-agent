import json
from datetime import timedelta
from types import SimpleNamespace
 
import pytest
 
from dukkan import config
from dukkan.retention import vouchers
from dukkan.retention.vouchers import issue_retention_voucher as issue
 
 
def ctx(customer):
    return SimpleNamespace(state={"customer_id": customer} if customer else {})
 
 
@pytest.fixture(autouse=True)
def tmp_vouchers(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOUCHER_DIR", tmp_path)
    return tmp_path
 
 
def test_issue_writes_file(tmp_vouchers):
    result = issue("DK-10517", ctx("C-1001"))
    assert result["issued"] is True
    assert (result["percent"], result["max_egp"]) == (15, 300)
    data = json.loads((tmp_vouchers / "DK-10517.json").read_text(encoding="utf-8"))
    assert data["order_id"] == "DK-10517"
    assert data["code"].startswith("DKN-")
 
 
def test_expires_in_30_days():
    result = issue("DK-10517", ctx("C-1001"))
    assert result["expires"] == (vouchers.today() + timedelta(days=30)).isoformat()
 
 
def test_no_second_voucher_for_same_order(tmp_vouchers):
    assert issue("DK-10517", ctx("C-1001"))["issued"] is True
    second = issue("DK-10517", ctx("C-1001"))
    assert second == {"issued": False, "reason": "ALREADY_ISSUED"}
    assert len(list(tmp_vouchers.glob("*.json"))) == 1
 
 
@pytest.mark.parametrize("customer,order_id,reason", [
    ("C-1001", "DK-10445", "CANCELLED"),
    ("C-1001", "DK-10490", "ON_TIME"),
    ("C-1001", "DK-10554", "ORDER_NOT_FOUND"),
    (None, "DK-10517", "NO_SESSION"),
    ("C-1001", "", "ORDER_NOT_FOUND"),
])
def test_refused_writes_nothing(tmp_vouchers, customer, order_id, reason):
    result = issue(order_id, ctx(customer))
    assert result == {"issued": False, "reason": reason}
    assert list(tmp_vouchers.glob("*.json")) == []
 
 
def test_result_has_no_cash_or_pii():
    result = issue("DK-10517", ctx("C-1001"))
    for key in ("name", "phone", "email", "address", "refund", "cash"):
        assert key not in result