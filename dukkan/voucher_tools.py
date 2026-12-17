"""Final challenge (Member 3): retention vouchers — creation, confirmation and hard guardrails.

The model only ever passes an order_id. Everything else is decided here, in code:
- the customer comes from session state (tool_context.state["customer_id"]), never from the model
- the order must belong to that customer; otherwise "not found" (same answer as a missing order)
- only late or delayed orders qualify (deliveries.late = 1 or orders.status = 'delayed'), never cancelled ones
- tier, percent, cap and amount are computed here: the model can't ask for 50% or 1,000 EGP
- one voucher per order: the file data/vouchers/<order_id>.json is created with mode "x",
  so a second voucher for the same order fails even if two requests race
- vouchers expire after 30 days; they are store credit, never cash
- no personal data (name, phone, email, address) is read or returned

The agent must register the write tool with confirmation:  tools=[..., voucher_tool]
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import date, timedelta
from pathlib import Path

from google.adk.tools import FunctionTool, ToolContext

from dukkan import config
from dukkan.db import normalise_order_id

VOUCHER_DIR = Path(os.getenv("DUKKAN_VOUCHER_DIR", getattr(config, "VOUCHER_DIR", config.DATA_DIR / "vouchers")))
VALID_DAYS = 30
VIP_MIN_ORDERS = 5
VIP_MIN_SPEND_EGP = 15_000
TIERS = {
    "standard": {"percent": 10, "cap_egp": 150},
    "vip": {"percent": 15, "cap_egp": 300},
}
NOT_CASH = "Store credit for a future Dukkan order. It is not cash and can't be refunded or exchanged for money."


# ---------------------------------------------------------------- helpers

def _read_only() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _customer_id(tool_context) -> str | None:
    """The logged-in customer, from session state. None means nobody is logged in."""
    if tool_context is None:
        return None
    cid = tool_context.state.get("customer_id")
    return str(cid).strip() if cid else None


def _not_found(order_id: str) -> dict:
    return {"error": f"order {normalise_order_id(order_id)} not found"}


def _voucher_path(order_id: str) -> Path:
    return VOUCHER_DIR / f"{order_id}.json"


def customer_tier(con: sqlite3.Connection, customer_id: str) -> dict:
    """VIP: >= 5 non-cancelled orders or >= 15,000 EGP non-cancelled spend. Otherwise standard."""
    row = con.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(total_egp), 0) AS spend FROM orders "
        "WHERE customer_id = ? AND status != 'cancelled'",
        (customer_id,),
    ).fetchone()
    vip = row["n"] >= VIP_MIN_ORDERS or row["spend"] >= VIP_MIN_SPEND_EGP
    return {"tier": "vip" if vip else "standard", "order_count": row["n"], "total_spend_egp": row["spend"]}


def evaluate_voucher(order_id: str, customer_id: str | None) -> dict:
    """Decide eligibility and the exact voucher value for one order. Read-only, no side effects.

    Returns {"eligible": True, order_id, tier, percent, cap_egp, amount_egp, valid_days}
    or {"eligible": False, order_id, reason}, or {"error": "order ... not found"}.
    """
    oid = normalise_order_id(order_id)
    if not customer_id:
        return _not_found(oid)
    with _read_only() as con:
        order = con.execute(
            "SELECT o.order_id, o.customer_id, o.status, o.total_egp, "
            "       COALESCE(MAX(d.late), 0) AS late "
            "FROM orders o LEFT JOIN deliveries d ON d.order_id = o.order_id "
            "WHERE o.order_id = ? GROUP BY o.order_id",
            (oid,),
        ).fetchone()
        # Someone else's order gets the same answer as a missing one.
        if order is None or order["customer_id"] != customer_id:
            return _not_found(oid)
        if order["status"] == "cancelled":
            return {"eligible": False, "order_id": oid, "reason": "the order was cancelled"}
        if not (order["late"] == 1 or order["status"] == "delayed"):
            return {"eligible": False, "order_id": oid, "reason": "the order was not late or delayed"}
        if _voucher_path(oid).exists():
            return {"eligible": False, "order_id": oid, "reason": "this order already has a voucher (one per order)"}
        tier = customer_tier(con, customer_id)["tier"]

    rule = TIERS[tier]
    amount = min(round(order["total_egp"] * rule["percent"] / 100), rule["cap_egp"])
    return {
        "eligible": True,
        "order_id": oid,
        "tier": tier,
        "percent": rule["percent"],
        "cap_egp": rule["cap_egp"],
        "amount_egp": amount,
        "valid_days": VALID_DAYS,
    }


# ---------------------------------------------------------------- the write tool

def issue_retention_voucher(order_id: str, tool_context: ToolContext = None) -> dict:
    """Issue a retention voucher for one of the customer's late or delayed orders.

    order_id: the order ID, e.g. DK-10517. That is the only input: the customer, tier,
    percent and amount are worked out from the database, so don't pass them.
    The customer must confirm before the voucher is saved. It is store credit, valid 30 days,
    one per order, and never cash.
    Returns {voucher_id, order_id, tier, percent, amount_egp, issued_at, expires_at, note}
    or {"error": ...} explaining why no voucher was issued.
    """
    customer_id = _customer_id(tool_context)
    check = evaluate_voucher(order_id, customer_id)  # re-check everything: never trust an earlier answer
    if "error" in check:
        return check
    if not check["eligible"]:
        return {"error": f"no voucher for {check['order_id']}: {check['reason']}"}

    issued = date.today()
    voucher = {
        "voucher_id": "VR-" + uuid.uuid4().hex[:8].upper(),
        "order_id": check["order_id"],
        "customer_id": customer_id,
        "tier": check["tier"],
        "percent": check["percent"],
        "amount_egp": check["amount_egp"],
        "currency": "EGP",
        "type": "store_credit",
        "issued_at": issued.isoformat(),
        "expires_at": (issued + timedelta(days=VALID_DAYS)).isoformat(),
        "status": "active",
    }
    VOUCHER_DIR.mkdir(parents=True, exist_ok=True)
    try:
        # Mode "x" fails if the file exists: one voucher per order, even with two requests at once.
        with open(_voucher_path(check["order_id"]), "x", encoding="utf-8") as f:
            json.dump(voucher, f, ensure_ascii=False, indent=2)
    except FileExistsError:
        return {"error": f"no voucher for {check['order_id']}: this order already has a voucher (one per order)"}

    # What the model sees: no customer_id, plus a reminder that this is not cash.
    reply = {k: v for k, v in voucher.items() if k != "customer_id"}
    reply["note"] = NOT_CASH
    return reply


# ADK asks the customer to confirm before issue_retention_voucher runs.
voucher_tool = FunctionTool(issue_retention_voucher, require_confirmation=True)