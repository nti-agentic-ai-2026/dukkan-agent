"""dukkan_retention: customer history, VIP tier and retention-voucher eligibility (Member 2).

Read-only. Every query is scoped to the customer_id in session state (set at
login by the guardrail callbacks); the model never chooses whose data it sees.
The customers table (names, phones, emails, addresses) is never read.

Agent tools (ADK fills in tool_context; the model never sees it):
    get_customer_history()               order count, non-cancelled spend, tier
    check_retention_eligibility(order_id) eligible, reason, discount rate and cap in EGP

Plain functions for other modules (no ADK needed), e.g. voucher_tools.py
re-checks eligibility right before it issues a voucher:
    customer_history(customer_id)
    evaluate_eligibility(order_id, customer_id)

Rules (spec "Policy and guardrails"):
    - Eligible only if the order is late: deliveries.late = 1 or orders.status = 'delayed'.
    - Cancelled and on-time orders never qualify. Loyalty (VIP) alone never qualifies.
    - Standard: 10% off, capped at EGP 150. VIP: 15% off, capped at EGP 300.
    - VIP = at least 5 non-cancelled orders, or EGP 15,000 in non-cancelled spend.
"""
from __future__ import annotations

import math

from google.adk.tools import ToolContext

from dukkan import config
from dukkan.db import ORDER_ID_RE, _connect, normalise_order_id

VIP_MIN_ORDERS = 5
VIP_MIN_SPEND_EGP = 15_000
TIERS = {
    "standard": {"discount_rate": 0.10, "cap_egp": 150},
    "vip": {"discount_rate": 0.15, "cap_egp": 300},
}


# --- Plain functions (customer_id passed in by trusted code) -----------------

def customer_history(customer_id: str) -> dict:
    """Order count, non-cancelled spend and tier for one customer. No personal details."""
    with _connect() as con:
        row = con.execute(
            "SELECT COUNT(*) AS order_count, COALESCE(SUM(total_egp), 0) AS spend_egp "
            "FROM orders WHERE customer_id = ? AND status != 'cancelled'",
            (customer_id,),
        ).fetchone()
    order_count, spend = int(row["order_count"]), int(row["spend_egp"])
    tier = "vip" if order_count >= VIP_MIN_ORDERS or spend >= VIP_MIN_SPEND_EGP else "standard"
    return {"order_count": order_count, "non_cancelled_spend_egp": spend, "tier": tier}


def _not_eligible(order_id: str, reason: str, tier: str | None = None) -> dict:
    out = {"order_id": order_id, "eligible": False, "reason": reason}
    if tier:
        out["tier"] = tier
    return out


def evaluate_eligibility(order_id: str, customer_id: str) -> dict:
    """Decide whether one of this customer's orders qualifies for a retention voucher.

    Someone else's order gets the same answer as a missing one, so the tool
    doesn't even confirm that the order exists (as get_order_status does).
    """
    oid = normalise_order_id(order_id)
    if not ORDER_ID_RE.match(oid):
        return {"error": "Invalid order ID. Order IDs look like DK-10482."}
    with _connect() as con:
        row = con.execute(
            "SELECT o.order_id, o.status, o.total_egp, MAX(COALESCE(d.late, 0)) AS late "
            "FROM orders o LEFT JOIN deliveries d ON d.order_id = o.order_id "
            "WHERE o.order_id = ? AND o.customer_id = ? GROUP BY o.order_id",
            (oid, customer_id),
        ).fetchone()
    if row is None:
        return {"error": f"order {oid} not found"}

    # Check only after verifying ownership so file existence cannot leak another order.
    if (config.VOUCHER_DIR / f"{oid}.json").exists():
        return _not_eligible(oid, "This order already has a voucher (one per order).")
    if row["status"] == "cancelled":
        return _not_eligible(oid, "The order was cancelled; cancelled orders don't qualify.")
    is_late = row["late"] == 1 or row["status"] == "delayed"
    tier = customer_history(customer_id)["tier"]
    if not is_late:
        # Loyalty alone never qualifies, so the tier doesn't change this answer.
        return _not_eligible(oid, "The order was not late or delayed.", tier)

    terms = TIERS[tier]
    total = int(row["total_egp"])
    discount = min(math.floor(total * terms["discount_rate"]), terms["cap_egp"])  # floor: never round up a promise
    reason = "The order is delayed." if row["status"] == "delayed" else "The order was delivered late."
    return {
        "order_id": oid,
        "eligible": True,
        "reason": reason,
        "tier": tier,
        "discount_rate": terms["discount_rate"],
        "discount_percent": round(terms["discount_rate"] * 100),
        "cap_egp": terms["cap_egp"],
        "order_total_egp": total,
        "discount_egp": discount,
    }


# --- Agent tools ---------------------------------------------------------------

def _session_customer(tool_context) -> str | None:
    if tool_context is None:
        return None
    return (tool_context.state.get("customer_id") or "").strip() or None


NO_CUSTOMER = {"error": "no logged-in customer in this session; can't look up retention details"}


def get_customer_history(tool_context: ToolContext = None) -> dict:
    """Get the logged-in customer's order history summary and loyalty tier.

    Takes no arguments: the customer comes from the logged-in session.
    Returns order_count (non-cancelled orders), non_cancelled_spend_egp and
    tier ("standard" or "vip"). VIP means at least 5 non-cancelled orders or
    EGP 15,000 in non-cancelled spend. Being VIP alone never earns a voucher.
    """
    customer = _session_customer(tool_context)
    if customer is None:
        return dict(NO_CUSTOMER)
    return customer_history(customer)


def check_retention_eligibility(order_id: str, tool_context: ToolContext = None) -> dict:
    """Check whether one of the customer's orders qualifies for a retention (apology) voucher.

    Call this before offering any voucher; never promise a discount without it.
    order_id: the order ID, e.g. DK-10517.
    Returns eligible (true/false), a reason, and when eligible: tier,
    discount_percent, cap_egp and discount_egp (the voucher value in EGP).
    Only late or delayed orders qualify; cancelled and on-time orders never do.
    Returns {"error": ...} if the order isn't found: ask the customer to check the number.
    """
    customer = _session_customer(tool_context)
    if customer is None:
        return dict(NO_CUSTOMER)
    result = evaluate_eligibility(order_id, customer)
    if tool_context is not None and "error" not in result:
        tool_context.state["current_order"] = result["order_id"]
    return result
