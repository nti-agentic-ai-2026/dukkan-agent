from google.adk.tools import ToolContext

from dukkan import config
from dukkan.db import _connect, normalise_order_id

TIERS = {"vip": (15, 300), "standard": (10, 150)}  # percent, cap in EGP
ELIGIBLE = ("LATE_DELIVERY", "STATUS_DELAYED")
ORDER_SQL = """
SELECT o.order_id, LOWER(o.status) AS status,
       EXISTS(SELECT 1 FROM deliveries d WHERE d.order_id = o.order_id AND d.late = 1) AS late
FROM orders o WHERE o.customer_id = ?
"""


def _reason(row) -> str:
    if row["status"] == "cancelled":
        return "CANCELLED"
    if (config.VOUCHER_DIR / f"{row['order_id']}.json").exists():
        return "ALREADY_ISSUED"
    if row["late"]:
        return "LATE_DELIVERY"
    if row["status"] == "delayed":
        return "STATUS_DELAYED"
    return "ON_TIME"


def _result(reason: str, order_id: str | None = None, **extra) -> dict:
    return {"eligible": reason in ELIGIBLE, "reason": reason, "order_id": order_id, **extra}


def check_retention_eligibility(order_id: str | None, tool_context: ToolContext) -> dict:
    """Check if an order qualifies for a retention voucher.

    order_id: like DK-10517, or null to pick the newest eligible order.
    """
    customer = tool_context.state.get("customer_id")
    if not customer:
        return _result("NO_SESSION")

    with _connect() as con:
        if order_id:
            oid = normalise_order_id(order_id)
            row = con.execute(ORDER_SQL + " AND o.order_id = ?", (customer, oid)).fetchone()
            if row is None:
                return _result("ORDER_NOT_FOUND", oid)
        else:
            rows = con.execute(ORDER_SQL + " ORDER BY o.placed_date DESC", (customer,))
            row = next((r for r in rows if _reason(r) in ELIGIBLE), None)
            if row is None:
                return _result("ON_TIME")

        oid, reason = row["order_id"], _reason(row)
        if reason not in ELIGIBLE:
            return _result(reason, oid)

        stats = con.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(total_egp), 0) AS spend FROM orders "
            "WHERE customer_id = ? AND LOWER(status) != 'cancelled'", (customer,)).fetchone()

    tier = "vip" if stats["n"] >= 5 or stats["spend"] >= 15000 else "standard"
    percent, cap = TIERS[tier]
    return _result(reason, oid, tier=tier, percent=percent, max_egp=cap, valid_days=30)