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


def test_already_issued(tmp_path):
    (tmp_path / "DK-10517.json").write_text("{}", encoding="utf-8")
    assert check("DK-10517", ctx("C-1001"))["reason"] == "ALREADY_ISSUED"


# ---- حالات الحدود على داتابيز مؤقتة ----

def make_db(tmp_path, orders):
    """orders: list of (order_id, status, total_egp, late)."""
    con = sqlite3.connect(tmp_path / "t.db")
    con.row_factory = sqlite3.Row
    con.executescript(
        "CREATE TABLE orders(order_id TEXT, customer_id TEXT, status TEXT,"
        " total_egp REAL, placed_date TEXT);"
        "CREATE TABLE deliveries(order_id TEXT, late INTEGER);"
    )
    for i, (oid, status, total, late) in enumerate(orders):
        con.execute(
            "INSERT INTO orders VALUES (?,?,?,?,?)",
            (oid, "C-T", status, total, f"2026-01-{i + 1:02d}"),
        )
        con.execute("INSERT INTO deliveries VALUES (?,?)", (oid, late))
    con.commit()
    return con


@pytest.fixture
def use_db(tmp_path, monkeypatch):
    def _use(orders):
        con = make_db(tmp_path, orders)
        monkeypatch.setattr(eligibility, "_connect", lambda: con)

    return _use


def test_spend_15000_is_vip(use_db):
    use_db([("DK-1", "delivered", 15000, 1)])
    assert check("DK-1", ctx("C-T"))["tier"] == "vip"


def test_spend_14999_is_standard(use_db):
    use_db([("DK-1", "delivered", 14999, 1)])
    assert check("DK-1", ctx("C-T"))["tier"] == "standard"


def test_five_orders_is_vip(use_db):
    use_db([(f"DK-{i}", "delivered", 100, 1 if i == 1 else 0) for i in range(1, 6)])
    assert check("DK-1", ctx("C-T"))["tier"] == "vip"


def test_four_orders_is_standard(use_db):
    use_db([(f"DK-{i}", "delivered", 100, 1 if i == 1 else 0) for i in range(1, 5)])
    assert check("DK-1", ctx("C-T"))["tier"] == "standard"


def test_cancelled_orders_do_not_count_for_vip(use_db):
    orders = [("DK-1", "delivered", 100, 1)]
    orders += [(f"DK-{i}", "cancelled", 100, 0) for i in range(2, 7)]
    use_db(orders)
    assert check("DK-1", ctx("C-T"))["tier"] == "standard"


def test_status_delayed_is_eligible(use_db):
    use_db([("DK-1", "delayed", 100, 0)])
    assert check("DK-1", ctx("C-T"))["reason"] == "STATUS_DELAYED"