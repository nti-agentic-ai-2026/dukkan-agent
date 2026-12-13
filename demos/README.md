# Instructor demos

Shown live or pre-built during Session 2 (Tue 8 Dec). Trainees can run them too after the session.

| When | Demo | Run | Needs |
| --- | --- | --- | --- |
| 10:15–10:40, Memory and RAG (3 min, live) | Retrieval results with scores, language filter, threshold | Open `demos/retrieval_scores.ipynb` in VS Code (course venv as kernel) and run all cells | Qdrant running and `python -m dukkan.rag.ingest` done; `pip install ipykernel` |
| 12:22–12:30, Multi-agent (8 min, live) | The Lab 2c team in ADK web | `adk web agents`, pick `dukkan_coordinator` (script in the instructor notes) | Lab 2c solution, Qdrant |
| 12:00–12:30, Multi-agent (3 min, pre-built) | The same team in CrewAI (manager agent, `Process.hierarchical`) | `python demos/crewai_coordinator/crew.py "DK-10482 فين؟"` | Its own venv: see `demos/crewai_coordinator/requirements-crewai.txt` |
| 15:00–15:20, Autonomy (10 min, pre-built) | A reflection loop that fixes a reply in the wrong dialect, then stops after two revisions | `python demos/reflection_loop.py` | Course venv, a model key |

Before the session, run each one once on the demo laptop: model outputs vary, so pick the example messages that show the point best, and keep a screenshot of a good run in case the network fails.

## Session 3

| When | Demo | Run | Needs |
| --- | --- | --- | --- |
| 11:30–11:45, MCP (3 min, live) | The MCP Inspector on the Dukkan server | `python -m mcp_server.server`, then `npx @modelcontextprotocol/inspector` and connect (Streamable HTTP, `http://127.0.0.1:8765/mcp`) | Node.js for the Inspector; Lab 3b solution |
| 12:20–12:50, Integration (15 min, live) | Courier webhook → stored event → scheduled job with retries → agent draft → approval queue → simulated send | Terminal 1: `python -m demos.integration.service --reset`. Terminal 2: `python -m demos.integration.send_webhook DK-10517 --fail 2`, then `--twice` for idempotency. Approve at `http://127.0.0.1:8090/docs` → `POST /approvals/{id}/approve`, then `GET /outbox` | A model key (or `--fake-llm`) |

The integration demo script (instructor notes, 12:35–12:50) maps to it like this:

1. **Webhook.** `send_webhook` posts `delivery_failed` for DK-10517.
2. **Scheduled job.** Within `--every` seconds (default 10) the job picks the event up. `POST /jobs/run-now` runs it at once.
3. **Agent draft.** The agent drafts an Egyptian-dialect message with the new slot.
4. **Approval queue.** `GET /approvals` shows the draft waiting. Approving it writes to the outbox; nothing is really sent.
5. **Retries and idempotency.**
   - `--fail 2` makes the courier answer 503 twice. The service log shows the retries, backing off 1s and then 2s.
   - `--twice` sends the same event twice; it is stored once.
6. **Ask the room:** which step would you never let the agent do alone?

Backup: run with `--fake-llm` if the model API is down. A screen recording of a good run is the last resort.
