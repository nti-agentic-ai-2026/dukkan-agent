"""Loyalty, eligibility and voucher tools for `dukkan_retention` (M2).

Reuses `dukkan.db._connect`, `normalise_order_id`, and `ORDER_ID_RE`.
All reads are strictly scoped to the logged-in `customer_id` in `tool_context.state`
and never query customer PII (`name`, `phone`, `email`, `address`).
"""
from __future__ import annotations

from google.adk.tools import ToolContext

from dukkan import config
from dukkan.db import ORDER_ID_RE, _connect, normalise_order_id  # noqa: F401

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


def get_customer_retention_profile(tool_context: ToolContext | None = None) -> dict:
    """Return the logged-in customer's loyalty tier, caps, spend summary and eligible orders.

    Read-only. Never returns PII.
    TODO(M2):
      - Query `orders` + `deliveries` scoped to `customer_id = _customer_id(tool_context)`.
      - Empirically verify VIP boundaries in `data/orders.db` (`C-1001`, `C-1004`, `C-1018`, `C-1003`, `C-1010`).
      - Cross-check `VOUCHER_DIR` for already-issued vouchers per order (`voucher_issued: bool`).
    """
    raise NotImplementedError("TODO(M2): implement get_customer_retention_profile")


def check_voucher_eligibility(order_id: str, tool_context: ToolContext | None = None) -> dict:
    """Check whether a specific order belonging to the logged-in customer qualifies for a voucher.

    Read-only.
    TODO(M2):
      - Validate `order_id` via `normalise_order_id` + `ORDER_ID_RE`.
      - Scope SQL to `AND customer_id = ?` (foreign orders e.g. `DK-10402` return `not found`).
      - Reject `cancelled` (`DK-10445`) and on-time (`DK-10490`) orders; allow `delayed` (`DK-10517`) or `late = 1` (`DK-10533`).
      - Wrap `delivery_note` as untrusted data (`customer_note`), never raw.
      - Compute `tier`, `discount_pct`, `max_cap_egp`, `expires_in_days=VOUCHER_EXPIRY_DAYS`, and duplicate status server-side.
    """
    raise NotImplementedError("TODO(M2): implement check_voucher_eligibility")


def issue_retention_voucher(order_id: str, reason: str, tool_context: ToolContext | None = None) -> dict:
    """Issue a one-time retention discount voucher (30-day expiry) for an eligible delayed/late order.

    Requires explicit customer confirmation via ADK `FunctionTool(..., require_confirmation=True)`.
    Intentionally accepts no tier/discount/cap/expiry/customer_id parameters so prompts cannot override caps.
    TODO(M2):
      - Re-run `check_voucher_eligibility(order_id, tool_context)` at write time.
      - Atomically check & write `VOUCHER_DIR / f"V-{year}-{seq}.json"` preventing duplicate vouchers per `order_id`.
    """
    raise NotImplementedError("TODO(M2): implement issue_retention_voucher")
