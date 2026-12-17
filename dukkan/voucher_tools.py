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
import uuid
from datetime import date, timedelta

from google.adk.tools import FunctionTool, ToolContext

from dukkan import config
from dukkan.db import normalise_order_id
from dukkan.retention_tools import evaluate_eligibility

VALID_DAYS = 30
NOT_CASH = "Store credit for a future Dukkan order. It is not cash and can't be refunded or exchanged for money."


# ---------------------------------------------------------------- helpers

def _customer_id(tool_context) -> str | None:
    """The logged-in customer, from session state. None means nobody is logged in."""
    if tool_context is None:
        return None
    cid = tool_context.state.get("customer_id")
    return str(cid).strip() if cid else None


def evaluate_voucher(order_id: str, customer_id: str | None) -> dict:
    """Decide eligibility and the exact voucher value for one order. Read-only, no side effects.

    Returns {"eligible": True, order_id, tier, percent, cap_egp, amount_egp, valid_days}
    or {"eligible": False, order_id, reason}, or {"error": "order ... not found"}.
    """
    if not customer_id:
        return {"error": f"order {normalise_order_id(order_id)} not found"}
    # Use the same customer-scoped query, tier, rounding and cap as the offer.
    decision = evaluate_eligibility(order_id, customer_id)
    if not decision.get("eligible"):
        return decision
    return {
        "eligible": True,
        "order_id": decision["order_id"],
        "tier": decision["tier"],
        "percent": decision["discount_percent"],
        "cap_egp": decision["cap_egp"],
        "amount_egp": decision["discount_egp"],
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

    confirmation = getattr(tool_context, "tool_confirmation", None)
    if getattr(confirmation, "confirmed", False) is not True:
        return {"error": "Explicit customer confirmation is required."}

    issued = date.today()
    voucher = {
        "voucher_id": "VR-" + uuid.uuid4().hex[:8].upper(),
        "order_id": check["order_id"],
        "customer_id": customer_id,
        "tier": check["tier"],
        "percent": check["percent"],
        "amount_egp": check["amount_egp"],
        "cap_egp": check["cap_egp"],
        "stackable": False,
        "currency": "EGP",
        "type": "store_credit",
        "issued_at": issued.isoformat(),
        "expires_at": (issued + timedelta(days=VALID_DAYS)).isoformat(),
        "status": "active",
    }
    config.VOUCHER_DIR.mkdir(parents=True, exist_ok=True)
    try:
        # Mode "x" fails if the file exists: one voucher per order, even with two requests at once.
        path = config.VOUCHER_DIR / f"{check['order_id']}.json"
        with path.open("x", encoding="utf-8") as f:
            json.dump(voucher, f, ensure_ascii=False, indent=2)
    except FileExistsError:
        return {"error": f"no voucher for {check['order_id']}: this order already has a voucher (one per order)"}

    # What the model sees: no customer_id, plus a reminder that this is not cash.
    reply = {k: v for k, v in voucher.items() if k != "customer_id"}
    reply["note"] = NOT_CASH
    return reply


# ADK asks the customer to confirm before issue_retention_voucher runs.
voucher_tool = FunctionTool(issue_retention_voucher, require_confirmation=True)
