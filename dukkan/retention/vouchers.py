import json
import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google.adk.tools import ToolContext

from dukkan import config
from dukkan.retention.eligibility import check_retention_eligibility


def today():
    return datetime.now(ZoneInfo("Africa/Cairo")).date()


def issue_retention_voucher(order_id: str, tool_context: ToolContext) -> dict:
    """Issue a retention voucher for an eligible order. The customer must confirm first."""
    if not order_id:
        return {"issued": False, "reason": "ORDER_NOT_FOUND"}
    check = check_retention_eligibility(order_id, tool_context)
    if not check["eligible"]:
        return {"issued": False, "reason": check["reason"]}

    oid = check["order_id"]
    voucher = {
        "code": "DKN-" + secrets.token_hex(4).upper(),
        "order_id": oid,
        "percent": check["percent"],
        "max_egp": check["max_egp"],
        "issued_on": today().isoformat(),
        "expires": (today() + timedelta(days=30)).isoformat(),
    }
    config.VOUCHER_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with open(config.VOUCHER_DIR / f"{oid}.json", "x", encoding="utf-8") as f:
            customer = tool_context.state.get("customer_id")
            json.dump({**voucher, "customer_id": customer}, f, indent=2)
    except FileExistsError:
        return {"issued": False, "reason": "ALREADY_ISSUED"}
    return {"issued": True, **voucher}