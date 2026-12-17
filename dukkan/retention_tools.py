"""Loyalty, eligibility and voucher tools for `dukkan_retention` (M2).

Reuses `dukkan.db._connect`, `normalise_order_id`, and `ORDER_ID_RE`.
All reads are strictly scoped to the logged-in `customer_id` in `tool_context.state`
and never query customer PII (`name`, `phone`, `email`, `address`).
"""
from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from google.adk.tools import ToolContext

from dukkan import config
from dukkan.db import ORDER_ID_RE, _connect, normalise_order_id  # noqa: F401
from dukkan.tools import UNTRUSTED_NOTE_WARNING

STANDARD_DISCOUNT_PCT = 10
STANDARD_MAX_CAP_EGP = 150
VIP_DISCOUNT_PCT = 15
VIP_MAX_CAP_EGP = 300
VIP_MIN_ORDERS = 5
VIP_MIN_SPEND_EGP = 15000
VOUCHER_EXPIRY_DAYS = 30

VOUCHER_DIR = config.VOUCHER_DIR


def _customer_id(tool_context: ToolContext | None) -> str:
    """Return the logged-in session customer_id, falling back to DEMO_CUSTOMER_ID."""
    state = getattr(tool_context, "state", None) or {}
    return state.get("customer_id") or config.DEMO_CUSTOMER_ID


def _tier(non_cancelled_orders: int, total_spend_egp: int) -> tuple[str, int, int]:
    """Return (tier, discount_pct, cap) from server-side constants only."""
    if non_cancelled_orders >= VIP_MIN_ORDERS or total_spend_egp >= VIP_MIN_SPEND_EGP:
        return "vip", VIP_DISCOUNT_PCT, VIP_MAX_CAP_EGP
    return "standard", STANDARD_DISCOUNT_PCT, STANDARD_MAX_CAP_EGP


def _not_found(order_id: str) -> dict:
    return {"eligible": False, "error": f"order {order_id} not found"}


def _voucher_files() -> list:
    if not VOUCHER_DIR.exists():
        return []
    return sorted(VOUCHER_DIR.glob("V-*.json"))


def _issued_order_ids() -> set[str]:
    """Order IDs with a voucher on disk. Any voucher blocks a duplicate, whatever its status."""
    issued: set[str] = set()
    for path in _voucher_files():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        oid = normalise_order_id(str(data.get("order_id") or ""))
        if oid:
            issued.add(oid)
    return issued


def _customer_summary(customer_id: str) -> tuple[int, int]:
    """Return (non-cancelled order count, non-cancelled spend) for one customer."""
    with _connect() as con:
        row = con.execute(
            "SELECT COUNT(CASE WHEN status <> 'cancelled' THEN 1 END) AS n, "
            "COALESCE(SUM(CASE WHEN status <> 'cancelled' THEN total_egp ELSE 0 END), 0) AS spend "
            "FROM orders WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
    return int(row["n"] or 0), int(row["spend"] or 0)


def _untrusted_note(note: str | None) -> dict | None:
    if not note:
        return None
    return {"untrusted_text": note, "warning": UNTRUSTED_NOTE_WARNING}


def _assess_order(order_id: str, tool_context: ToolContext | None) -> dict:
    """Shared eligibility assessment used by the read tool and the write tool."""
    customer_id = _customer_id(tool_context)
    oid = normalise_order_id(order_id or "")
    if not ORDER_ID_RE.match(oid):
        return _not_found(oid)

    n, spend = _customer_summary(customer_id)
    tier, pct, cap = _tier(n, spend)
    issued = oid in _issued_order_ids()

    with _connect() as con:
        row = con.execute(
            "SELECT o.order_id, o.status, o.total_egp, o.delivery_note, COALESCE(d.late, 0) AS late "
            "FROM orders o LEFT JOIN deliveries d ON d.order_id = o.order_id "
            "WHERE o.order_id = ? AND o.customer_id = ?",
            (oid, customer_id),
        ).fetchone()
    if row is None:
        return _not_found(oid)  # foreign orders look exactly like missing orders

    status = row["status"]
    late = bool(row["late"])
    eligible = status != "cancelled" and (status == "delayed" or late)
    reason = ""
    if status == "cancelled":
        reason = "cancelled"
    elif not eligible:
        reason = "on_time"
    elif issued:
        eligible = False
        reason = "voucher_issued"

    result = {
        "eligible": eligible,
        "order_id": oid,
        "status": status,
        "late": late,
        "total_egp": int(row["total_egp"] or 0),
        "tier": tier,
        "discount_pct": pct,
        "max_cap_egp": cap,
        "expires_in_days": VOUCHER_EXPIRY_DAYS,
        "voucher_issued": issued,
        "reason": reason,
    }
    note = _untrusted_note(row["delivery_note"])
    if note:
        result["customer_note"] = note
    return result


def get_customer_retention_profile(tool_context: ToolContext | None = None) -> dict:
    """Return the logged-in customer's loyalty tier, caps, spend summary and eligible orders.

    Read-only. Never returns PII.
    """
    customer_id = _customer_id(tool_context)
    n, spend = _customer_summary(customer_id)
    tier, pct, cap = _tier(n, spend)
    issued = _issued_order_ids()

    with _connect() as con:
        rows = con.execute(
            "SELECT o.order_id, o.status, COALESCE(d.late, 0) AS late, o.total_egp "
            "FROM orders o LEFT JOIN deliveries d ON d.order_id = o.order_id "
            "WHERE o.customer_id = ? ORDER BY o.order_id",
            (customer_id,),
        ).fetchall()

    eligible_orders = []
    for row in rows:
        late = bool(row["late"])
        status = row["status"]
        if status == "cancelled" or not (status == "delayed" or late):
            continue
        oid = row["order_id"]
        eligible_orders.append(
            {
                "order_id": oid,
                "status": status,
                "late": late,
                "total_egp": int(row["total_egp"] or 0),
                "voucher_issued": oid in issued,
            }
        )

    return {
        "tier": tier,
        "discount_pct": pct,
        "max_cap_egp": cap,
        "non_cancelled_orders": n,
        "total_spend_egp": spend,
        "eligible_orders": eligible_orders,
    }


def check_voucher_eligibility(order_id: str, tool_context: ToolContext | None = None) -> dict:
    """Check whether a specific order belonging to the logged-in customer qualifies."""
    return _assess_order(order_id, tool_context)


def _acquire_voucher_lock():
    """A tiny cross-process lock file, so duplicate checks cannot race."""
    VOUCHER_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = VOUCHER_DIR / ".voucher.lock"
    for _ in range(100):
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            return fd, lock_path
        except FileExistsError:
            time.sleep(0.01)
    return None, lock_path


def _discount_egp(total_egp: int, discount_pct: int, cap_egp: int) -> int:
    raw = (Decimal(total_egp) * Decimal(discount_pct) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return min(int(raw), cap_egp)


def _write_json_atomic(path, data: dict) -> None:
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def issue_retention_voucher(order_id: str, reason: str, tool_context: ToolContext | None = None) -> dict:
    """Issue a one-time retention discount voucher (30-day expiry) for an eligible order.

    Requires explicit customer confirmation via ADK
    `FunctionTool(..., require_confirmation=True)`. No tier/discount/cap/expiry/customer_id
    arguments are accepted, so a prompt cannot override the server-side rules.
    """
    reason_text = (reason or "").strip()[:200]
    if not reason_text:
        return {"error": "a reason is required"}

    initial = _assess_order(order_id, tool_context)
    if "error" in initial or not initial["eligible"]:
        return {"error": initial.get("error") or initial.get("reason") or "order is not eligible"}

    fd, lock_path = _acquire_voucher_lock()
    if fd is None:
        return {"error": "voucher store is busy; try again"}

    try:
        current = _assess_order(order_id, tool_context)
        if "error" in current or not current["eligible"]:
            return {"error": current.get("error") or current.get("reason") or "order is not eligible"}

        oid = current["order_id"]
        now = datetime.now(timezone.utc)
        year = now.year
        used_ids = {p.stem for p in _voucher_files()}
        seq = 1
        while f"V-{year}-{seq:04d}" in used_ids:
            seq += 1
        voucher_id = f"V-{year}-{seq:04d}"

        discount = _discount_egp(
            current["total_egp"], current["discount_pct"], current["max_cap_egp"]
        )
        voucher = {
            "voucher_id": voucher_id,
            "customer_id": _customer_id(tool_context),  # audit only; never returned to the model
            "order_id": oid,
            "type": "discount_voucher",
            "non_cash": True,
            "tier": current["tier"],
            "discount_pct": current["discount_pct"],
            "total_egp": current["total_egp"],
            "discount_egp": discount,
            "max_cap_egp": current["max_cap_egp"],
            "status": "active",
            "created_at": now.isoformat(timespec="seconds"),
            "expires_at": (now + timedelta(days=VOUCHER_EXPIRY_DAYS)).isoformat(timespec="seconds"),
            "reason": reason_text,
        }
        _write_json_atomic(VOUCHER_DIR / f"{voucher_id}.json", voucher)

        return {
            "voucher_id": voucher_id,
            "order_id": oid,
            "tier": current["tier"],
            "discount_pct": current["discount_pct"],
            "discount_egp": discount,
            "max_cap_egp": current["max_cap_egp"],
            "expires_in_days": VOUCHER_EXPIRY_DAYS,
            "expires_at": voucher["expires_at"],
            "status": "active",
        }
    finally:
        os.close(fd)
        lock_path.unlink(missing_ok=True)
