import sqlite3
from types import SimpleNamespace
 
import pytest
 
from dukkan import config
from dukkan.retention import eligibility
from dukkan.retention.eligibility import check_retention_eligibility as check
 
 
def ctx(customer):
    return SimpleNamespace(state={"customer_id": customer} if customer else {})
 
 
@pytest.fixture(autouse=True)
def tmp_vouchers(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "VOUCHER_DIR", tmp_path)
 
 
# ---- الحالات على الداتا الحقيقية ----
 
@pytest.mark.parametrize("customer,order_id,tier", [
    ("C-1001", "DK-10517", "vip"),
    ("C-1002", "DK-10554", "standard"),
    ("C-1004", "DK-10556", "vip"),
    ("C-1028", "DK-10453", "vip"),
])
def test_eligible(customer, order_id, tier):
    result = check(order_id, ctx(customer))
    assert (result["eligible"], result["tier"]) == (True, tier)
 
 
@pytest.mark.parametrize("customer,order_id,reason", [
    ("C-1001", "DK-10445", "CANCELLED"),
    ("C-1001", "DK-10490", "ON_TIME"),
    ("C-1001", "DK-10554", "ORDER_NOT_FOUND"),
    (None, "DK-10517", "NO_SESSION"),
])
def test_refused(customer, order_id, reason):
    assert check(order_id, ctx(customer))["reason"] == reason
 
 
def