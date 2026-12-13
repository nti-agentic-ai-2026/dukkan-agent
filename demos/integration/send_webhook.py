"""Send a fake courier webhook to the integration demo service.

    python -m demos.integration.send_webhook DK-10517              # delivery_failed event
    python -m demos.integration.send_webhook DK-10517 --fail 2     # courier API returns 503 twice first
    python -m demos.integration.send_webhook DK-10517 --twice      # same event_id twice: stored once
"""
import argparse
import json
import uuid

import httpx

BASE = "http://127.0.0.1:8090"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("order_id")
    ap.add_argument("--fail", type=int, default=0, help="make the courier API answer 503 this many times")
    ap.add_argument("--twice", action="store_true", help="send the same event twice (idempotency)")
    args = ap.parse_args()
    if args.fail:
        print(httpx.post(f"{BASE}/fake-courier/fail", params={"times": args.fail}).json())
    event = {"event_id": "EV-" + uuid.uuid4().hex[:8], "type": "delivery_failed", "order_id": args.order_id,
             "reason": "customer not available"}
    for _ in range(2 if args.twice else 1):
        r = httpx.post(f"{BASE}/webhooks/courier", json=event)
        print(r.status_code, json.dumps(r.json(), ensure_ascii=False))


if __name__ == "__main__":
    main()
