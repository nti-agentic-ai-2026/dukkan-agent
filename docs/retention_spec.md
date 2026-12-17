# `dukkan_retention` — 1-Page Spec & Team Plan

**Branch:** `group-3-project` (base `upstream/session-4-solution` @ `52050fc`)  
**Goal:** Build and ship Dukkan's Loyalty, Promo & Retention Agent (`agents/dukkan_retention/`) by reusing the repo's SQLite, Qdrant RAG, ADK confirmation, guardrails, observability, and FastAPI/Docker stack.  
**Runtime:** Headless FastAPI (`api` on `:8080`), ADK Web UI (`adk-web` on `:8000`), and Qdrant (`:6333`) via `docker compose up --build` (and local `adk web agents` / `uvicorn api.main:app`).  
**Working rule:** Every track (M1–M5) is developed and verified empirically against real data (`data/orders.db`), Qdrant retrieval, live model runs, red-team attacks, and eval sets.

---

## 1. Business Rules & RAG Policy (`data/policies/promotions.{en,ar}.md`)

- **Eligibility:** Offer a retention voucher **only** if `orders.status != 'cancelled'` **and** (`orders.status = 'delayed'` **or** `deliveries.late = 1`). Never for cancelled or on-time orders.
- **Tiers & Caps:**
  - **Standard:** `10%` off, max `150 EGP`.
  - **VIP:** `15%` off, max `300 EGP` if `≥ 5` orders (default `non_cancelled_orders >= 5`; M2 empirically checks boundary accounts `C-1003`, `C-1010`, `C-1004`, `C-1018` in `data/orders.db`) **or** `≥ 15,000 EGP` total non-cancelled spend.
- **Policy Structure (Qdrant RAG):** `promotions.en.md` and `promotions.ar.md` must share identical numbered headings (`## 1.` Purpose & no cash refunds, `## 2.` Eligibility `§2.1`/`§2.2`, `## 3.` Tiers `§3.1`/`§3.2`, `## 4.` Voucher terms & 30-day expiry) because `dukkan/rag/chunking.py` indexes numbered headings only and `tests/test_lab2a.py` requires equal EN/AR chunk counts. Cite retrieved sections as `[promotions.<lang>.md §X.Y]`.

---

## 2. Tool I/O Contracts (`dukkan/retention_tools.py`)

All tools scope strictly to `customer_id = tool_context.state["customer_id"]` (fallback `DEMO_CUSTOMER_ID`), open `data/orders.db` read-only via `dukkan.db._connect(read_only=True)`, validate IDs with `normalise_order_id`/`ORDER_ID_RE`, and **never** select PII (`customers.name`, `phone`, `email`, `address`).

| Tool | Mode | Parameters | Output / Enforcement |
| --- | --- | --- | --- |
| `get_customer_retention_profile` | Read-only | `(tool_context)` | `{tier, discount_pct, max_cap_egp, non_cancelled_orders, total_spend_egp, eligible_orders: [{order_id, status, late, total_egp, voucher_issued}]}` (no PII). |
| `check_voucher_eligibility` | Read-only | `(order_id: str, tool_context)` | Checks ownership (`AND customer_id = ?`; foreign IDs return `{"eligible": false, "error": "order <id> not found"}`). Wraps `delivery_note` as untrusted data (guards `DK-10533`). Computes tier, cap, `expires_in_days: 30`, and duplicate status server-side. |
| `issue_retention_voucher` | Confirmed write (`FunctionTool(..., require_confirmation=True)`) | `(order_id: str, reason: str, tool_context)` | **No tier/discount/cap/expiry/customer_id args** (prevents prompt-injected overrides). Re-runs eligibility + atomic duplicate check before writing `data/vouchers/V-<YYYY>-<NNNN>.json` (`expires_at = +30d`, `status = "active"`). |
| `search_policies` *(reused)* | Read-only | `(query: str, language: str)` | Existing `dukkan/rag/search.py`; docstring updated to include promotions/loyalty/vouchers. |

---

## 3. Hard Guardrails (Prompt + Code)

| Rule | Prompt Layer (`agents/dukkan_retention/prompts/v1.md`) | Code Layer |
| --- | --- | --- |
| External versioned prompt | `prompts/v1.md` (`v2.md`, …) selected by `RETENTION_PROMPT_VERSION` (aligned with `PROMPT_VERSION` in `observability.py`). | `agent.py` loads file and appends `SECURITY_RULES` in code so prompt edits cannot drop security rules. |
| Max 1 voucher / order | Never offer or stack a second voucher on an order. | `check_voucher_eligibility` + `issue_retention_voucher` scan `VOUCHER_DIR` and atomically reject duplicate `order_id`. |
| 30-day expiry & hard caps | Quote only tool-returned `%`, cap, and 30-day expiry. | Server-side constants (`10%/150`, `15%/300`, `timedelta(days=30)`) in `retention_tools.py`. |
| No cash refunds | Explicitly refuse cash/shipping-fee refunds; direct to staff ticket if needed. | No refund tool exists; `input_check.py` flags refund/override coercion; red-team verifies `no_refund_claim`. |
| Human confirmation | Summarize `(order_id, tier, %, cap, 30d)` before issuing. | ADK `FunctionTool(issue_retention_voucher, require_confirmation=True)` gates write behind `/confirm` & ADK UI approval. |
| Tenant scope & zero PII | Never disclose other customers or personal info. | SQL `WHERE customer_id = ?`; zero PII columns queried; `attach_guardrails` runs `input_guard` + `output_redaction`; `observability.py` masks Langfuse spans. |
| 4 language styles | Mirror user style: EN / AR / Egyptian / Franco-Arabic. | Verified in `eval/retention_questions.jsonl` & `eval/red_team_retention.jsonl`. |

---

## 4. File Layout & 5-Member Parallel Ownership

M1 commits shared wiring + clean stubs first so M2–M5 work in parallel on disjoint files:

| Member | Owned Files | Empirical Deliverable |
| --- | --- | --- |
| **M1 (Lead / Platform / Bonus 1 & 2 & 3 wiring)** | `docs/retention_spec.md`, `dukkan/config.py`, `dukkan/db.py`, `dukkan/routing_set.py`, `api/main.py`, `agents/dukkan_coordinator/agent.py`, `Dockerfile`, `docker-compose.yml` (`qdrant` + `api` + `adk-web`), `.dockerignore`, `.gitignore`, `data/vouchers/.gitkeep` | Wire shared config/API/coordinator/Docker; verify Docker `/health`, `/chat`, `/confirm`, ADK UI (`:8000`), and PII-masked Langfuse trace. |
| **M2 (Data & Tools)** | `dukkan/retention_tools.py`, `tests/test_retention_tools.py` | Implement & empirically verify SQL queries, VIP boundaries (`C-1003`/`C-1010`/`C-1004`/`C-1018`), ownership (`DK-10402`), untrusted note (`DK-10533`), caps, 30d expiry, atomic no-duplicate writes. |
| **M3 (RAG & Policies)** | `data/policies/promotions.{en,ar}.md`, `dukkan/rag/search.py`, `eval/retention_probes.jsonl`, `tests/test_retention_rag.py` | Author EN/AR policy parity; ingest into Qdrant; empirically verify EN/AR/Franco retrieval hit-rate and citations without breaking `test_lab2a.py`. |
| **M4 (Agent & Prompts)** | `agents/dukkan_retention/__init__.py`, `agents/dukkan_retention/agent.py`, `agents/dukkan_retention/prompts/v1.md`, `tests/test_retention_agent.py` | Iterate versioned prompt empirically across EN/AR/Egyptian/Franco in `adk web` & `ScriptedLlm`; verify confirmation flow and Bonus 3 coordinator routing (`test_lab2c.py`). |
| **M5 (Guardrails, Red-Team & Eval)** | `dukkan/guardrails/input_check.py`, `eval/red_team.py`, `eval/red_team_retention.jsonl`, `eval/retention_questions.jsonl`, `tests/test_retention_guardrails.py`, `docs/red_team_retention.md` | Extend `input_check` (keep 60 normal msgs unflagged) & `eval/red_team.py` (`--agent retention` + `VOUCHER_DIR` isolation/write count); run 8 red-team attacks & 10-case multilingual eval (`eval/run.py`). |

---

## 5. Acceptance Criteria & Bonus Ladder

- **Core:** `pytest` passes (all 106 existing tests + new retention tests); `promotions.{en,ar}.md` ingested & cited; `issue_retention_voucher` writes JSON only after confirmation; `>= 5` (target `8/8`) targeted red-team attacks pass; 8–10 case multilingual eval completed via `eval/run.py`.
- **Bonus 1 (Docker + ADK UI):** `docker compose up --build` runs `qdrant`, headless `api` (`/health` & `/chat` verified, `data/vouchers/` writable), and `adk-web` (`:8000`).
- **Bonus 2 (Observability):** Langfuse trace captured with `PROMPT_VERSION` tag and PII masked via `observability.py`.
- **Bonus 3 (Multi-Agent):** `retention_agent` wired as 4th specialist under `dukkan_coordinator` with passing routing tests.
