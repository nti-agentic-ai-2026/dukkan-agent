"""Session 3 integration demo: webhook, idempotency, retries, approval (no model, no network).

TestClient is used without "with", so the app's lifespan (the scheduler loop) doesn't start;
the tests run the job themselves with process_pending().
"""
import httpx
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def demo(tmp_path, monkeypatch):
    from demos.integration import service

    monkeypatch.setattr(service, "DB", tmp_path / "demo.db")
    monkeypatch.setattr(service, "USE_FAKE_LLM", True)
    return service


def test_webhook_is_idempotent(demo):
    client = TestClient(demo.app)
    ev = {"event_id": "EV-1", "type": "delivery_failed", "order_id": "DK-10517"}
    assert client.post("/webhooks/courier", json=ev).json()["status"] == "accepted"
    assert client.post("/webhooks/courier", json=ev).json()["status"] == "duplicate ignored"
    assert len(client.get("/events").json()) == 1


async def test_job_retries_503s_then_drafts_once_and_waits_for_approval(demo, monkeypatch):
    slept = []

    async def no_sleep(s):
        slept.append(s)

    monkeypatch.setattr(demo, "_sleep", no_sleep)
    transport = httpx.ASGITransport(app=demo.app)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(demo.httpx, "AsyncClient",
                        lambda **kw: real_client(transport=transport, base_url="http://127.0.0.1:8090", **kw))

    client = TestClient(demo.app)
    client.post("/fake-courier/fail", params={"times": 2})
    client.post("/webhooks/courier", json={"event_id": "EV-2", "type": "delivery_failed", "order_id": "DK-10517"})
    await demo.process_pending()
    await demo.process_pending()  # a second run must not draft again
    drafts = client.get("/approvals").json()
    assert len(drafts) == 1 and drafts[0]["status"] == "waiting" and "DK-10517" in drafts[0]["message"]
    assert slept == [1, 2]  # two 503s: backoff 1s, then 2s
    assert client.get("/outbox").json() == []  # nothing sent before approval
    assert client.post(f"/approvals/{drafts[0]['draft_id']}/approve").json()["status"] == "sent (simulated)"
    assert len(client.get("/outbox").json()) == 1
