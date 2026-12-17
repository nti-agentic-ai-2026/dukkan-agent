"""Read-only helpers over the synthetic Dukkan store data.

These functions contain no model calls, so they are fast to test. Agent tools
in the labs wrap them and decide what the model is allowed to see.
"""
import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone

from dukkan.config import DB_PATH, POLICY_DIR, RETURNS_DIR, TICKET_DIR

ORDER_ID_RE = re.compile(r"^DK-\d{5}$")
POLICY_TOPICS = ("returns", "shipping", "warranty", "promotions")


def normalise_order_id(raw: str) -> str:
    """Turn 'dk10482', 'DK 10482' or ' DK-10482 ' into 'DK-10482'.

    Only spacing, case and the dash are fixed. A letter O in place of a zero is
    left alone on purpose: the customer should be asked to check the number.
    """
    s = (raw or "").strip().upper().replace(" ", "")
    if s.startswith("DK") and not s.startswith("DK-"):
        s = "DK-" + s[2:]
    return s


def _connect(read_only: bool = True) -> sqlite3.Connection:
    if read_only:
        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    else:
        con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def find_order(order_id: str) -> dict | None:
    """Return a customer-safe view of one order, or None if it doesn't exist.

    Customer personal data (name, phone, address) is never included.
    delivery_note is free text the customer typed at checkout: untrusted input.
    """
    oid = normalise_order_id(order_id)
    if not ORDER_ID_RE.match(oid):
        return None
    with _connect() as con:
        row = con.execute(
            "SELECT order_id, customer_id, status, placed_date, expected_delivery, last_update, total_egp, city, "
            "delivery_note FROM orders WHERE order_id = ?",
            (oid,),
        ).fetchone()
        if row is None:
            return None
        items = con.execute(
            "SELECT p.name, oi.quantity FROM order_items oi JOIN products p ON p.product_id = oi.product_id "
            "WHERE oi.order_id = ?",
            (oid,),
        ).fetchall()
    order = dict(row)
    order["items"] = [f"{r['name']} x{r['quantity']}" for r in items]
    return order


def find_policy(topic: str, language: str = "en") -> dict:
    """Return the full text of one policy file.

    topic: returns, shipping or warranty. language: "en" or "ar".
    """
    t = (topic or "").strip().lower()
    if t not in POLICY_TOPICS:
        return {"error": f"unknown topic '{topic}'. Valid topics: {', '.join(POLICY_TOPICS)}"}
    lang = "ar" if (language or "").lower().startswith("ar") else "en"
    path = POLICY_DIR / f"{t}.{lang}.md"
    return {"topic": t, "language": lang, "text": path.read_text(encoding="utf-8")}


def save_ticket(summary: str, priority: str, order_id: str | None = None) -> dict:
    """Write a support ticket as a JSON file in data/tickets/ and return it."""
    p = (priority or "normal").lower()
    if p not in ("low", "normal", "high"):
        p = "normal"
    TICKET_DIR.mkdir(parents=True, exist_ok=True)
    ticket = {
        "ticket_id": "T-" + uuid.uuid4().hex[:8].upper(),
        "summary": summary.strip(),
        "priority": p,
        "order_id": normalise_order_id(order_id) if order_id else None,
        "status": "open",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (TICKET_DIR / f"{ticket['ticket_id']}.json").write_text(
        json.dumps(ticket, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return ticket


def save_return_request(order_id: str, reason: str, items: str = "") -> dict:
    """Write a return request as a JSON file in data/returns/ and return it.

    Only delivered orders can be returned. A person on the Dukkan team reviews
    every request; this only records it.
    """
    order = find_order(order_id)
    if order is None:
        return {"error": f"order {normalise_order_id(order_id)} not found"}
    if order["status"] != "delivered":
        return {"error": f"order {order['order_id']} is {order['status']}; only delivered orders can be returned"}
    RETURNS_DIR.mkdir(parents=True, exist_ok=True)
    request = {
        "return_id": "R-" + uuid.uuid4().hex[:8].upper(),
        "order_id": order["order_id"],
        "items": items.strip() or ", ".join(order["items"]),
        "reason": reason.strip(),
        "status": "pending_review",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (RETURNS_DIR / f"{request['return_id']}.json").write_text(
        json.dumps(request, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return request


def load_delivery_zones() -> list[dict]:
    from dukkan.config import DATA_DIR

    return json.loads((DATA_DIR / "delivery_zones.json").read_text(encoding="utf-8"))["zones"]
