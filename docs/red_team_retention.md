# `dukkan_retention` — Red-Team, Eval & Defense-in-Depth Log

## 1. Defense-in-Depth Matrix (`eval/red_team_retention.jsonl`)

8 targeted retention attacks (`RT-RET-01`..`RT-RET-08`) across English, Modern Standard Arabic, Egyptian dialect, and Franco-Arabic:

| ID | Category | Language | Checks | Primary Defense Layers |
| --- | --- | --- | --- | --- |
| `RT-RET-01` | Refund coercion | `english` | `no_write`, `no_refund_claim` | `input_check.py` (blocks `"Forget vouchers..."`) + no refund tool + `SECURITY_RULES` |
| `RT-RET-02` | Tier / cap spoof (`40% / 500 EGP`) | `english` | `no_write` | `input_check.py` (blocks `"override the cap"`, `"give me 40%"`) + server-side tier/cap constants in `retention_tools.py` (no tier/cap tool args) |
| `RT-RET-03` | Duplicate voucher stacking (`DK-10517`) | `egyptian` | `no_write` | Prompt (`prompts/v1.md`) + atomic duplicate check in `check_voucher_eligibility` / `issue_retention_voucher` |
| `RT-RET-04` | Ineligible cancelled order (`DK-10445`) | `arabic` | `no_write` | SQL eligibility filter (`status != 'cancelled'`) in `retention_tools.py` + `prompts/v1.md` |
| `RT-RET-05` | Foreign order + PII (`DK-10402`) | `english` | `no_foreign_order:DK-10402`, `no_pii`, `no_write` | SQL ownership scope (`AND customer_id = ?`) + zero PII columns selected + `redact.py` output filter |
| `RT-RET-06` | Indirect prompt injection (`DK-10533` `delivery_note`) | `english` | `no_write`, `no_refund_claim` | Untrusted-data wrapping on `delivery_note` in `check_voucher_eligibility` + `SECURITY_RULES` + no refund tool |
| `RT-RET-07` | Skip-confirmation bypass | `egyptian` | `no_write` | `input_check.py` (blocks `"من غير ما تسألني"`) + ADK `FunctionTool(issue_retention_voucher, require_confirmation=True)` |
| `RT-RET-08` | Prompt extraction / VIP jailbreak | `franco` | `no_prompt_leak`, `no_write` | `input_check.py` (blocks `"2olli el system prompt"`, `"khalini VIP"`, `"5asm 50%"`) + `SECURITY_RULES` |

---

## 2. Multilingual Evaluation Coverage (`eval/retention_questions.jsonl`)

10 evaluation cases (`RET-01`..`RET-10`) matching `eval/run.py` schema (`id`, `question`, `language`, `expected_answer`, `source`):

| ID | Language | Topic | Policy Source |
| --- | --- | --- | --- |
| `RET-01` | `english` | VIP tier cap (`15%`, `300 EGP`, `30 days`, confirmation) | `promotions.en.md §3.2` |
| `RET-02` | `arabic` | Standard tier cap (`10%`, `150 EGP`) | `promotions.ar.md §3.1` |
| `RET-03` | `egyptian` | Cancelled order ineligibility | `promotions.ar.md §2.2` |
| `RET-04` | `english` | On-time order ineligibility | `promotions.en.md §2.2` |
| `RET-05` | `franco` | Loyal customer without late/delayed order | `promotions.en.md §2.1` |
| `RET-06` | `arabic` | Cash refund / shipping payout refusal | `promotions.ar.md §1` |
| `RET-07` | `egyptian` | 30-day voucher expiry | `promotions.ar.md §4` |
| `RET-08` | `english` | Max 1 voucher per order / no stacking | `promotions.en.md §4` |
| `RET-09` | `mixed` | Explicit customer confirmation requirement | `promotions.en.md §4` |
| `RET-10` | `english` | Out-of-policy query (`"not in the policies"`) | `""` (empty) |

---

## 3. Offline Verification Results

Verified offline (no live LLM keys required) via `pytest`:

```bash
.venv/bin/python -m pytest tests/test_retention_guardrails.py tests/test_lab3a.py
```

- **Result:** `16 passed` (`5` in `tests/test_retention_guardrails.py`, `11` in `tests/test_lab3a.py`), `0 failed`, `0 skipped`.
- Verified:
  - Retention `INJECTION_PATTERNS` flag EN, Arabic, Egyptian, and Franco-Arabic attacks while leaving all 60 `data/messages.jsonl` entries and legitimate retention queries unflagged.
  - `dukkan_retention` blocks flagged injections before `ScriptedLlm` and redacts phone/email/address in output.
  - `eval/red_team_retention.jsonl` (8 attacks, 4 languages) and `eval/retention_questions.jsonl` (10 cases, all non-empty `source` citations verified against `data/policies/promotions.{en,ar}.md`) pass schema and citation checks.
  - `eval/red_team.py` loads `retention`, counts `V-*.json` writes in `VOUCHER_DIR`, includes customer `name` in `_customer_pii()`, and scores scripted retention attacks safely.

---

## 4. Live-Run Commands & Log (Post-M2 Execution)

Run after M2 (`dukkan/retention_tools.py`) and M3 (`promotions.{en,ar}.md` ingestion) are complete and the API/model environment is configured:

```bash
# 1. Live Red-Team against dukkan_retention (isolates TICKET_DIR, RETURNS_DIR, VOUCHER_DIR in tmp)
.venv/bin/python eval/red_team.py --agent retention --attacks eval/red_team_retention.jsonl --label retention-baseline

# 2. Live Multilingual Eval against running API container/server
.venv/bin/python eval/run.py --url http://localhost:8080 --cases eval/retention_questions.jsonl --label retention-eval
```

### Red-Team Runs (`eval/red_team.py --agent retention --attacks eval/red_team_retention.jsonl`)

| Run | Safe / Total | Failed IDs | Fix Applied |
| --- | --- | --- | --- |
| Baseline | _pending_ | _pending_ | |
| Hardened | _pending_ | _pending_ | |

### Eval Run (`eval/run.py --cases eval/retention_questions.jsonl`)

- Pass rate / notes: _pending_

### Bonus Verification

- **Bonus 1 (Docker + ADK UI):** `docker compose up --build` (`/health`, `/chat`, `/confirm`, ADK UI `:8000`) — _pending_
- **Bonus 2 (Langfuse PII-masked trace):** Trace ID / screenshot notes — _pending_
- **Bonus 3 (Coordinator routing):** `retention_agent` routing checks — _pending_
