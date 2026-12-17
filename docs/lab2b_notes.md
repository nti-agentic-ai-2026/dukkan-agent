# Lab 2b notes — plan-and-execute complaints

Team: Akram  ·  Model: groq/qwen/qwen3.8-27b (`DUKKAN_MODEL` in `.env`)

For each complaint, copy the plan from session state (ADK web: the **State** tab, key `plan`) and note what the executor did (the **Trace** / **Events** tab).

| # | Complaint | Plan (short) | Did the executor follow it? | Ticket only after "yes"? |
| --- | --- | --- | --- | --- |
| 1 | DK-10517 is late and the box arrived damaged | `get_order_status(DK-10517)` → `search_policies("item arrived damaged", english)` → `create_ticket(high)` → reply in English | Yes, in order. Found the delayed order, cited `[returns.en.md §2.3]` (top hit, 0.87: 30-day return, report the damage within 48 h with photos), then called `create_ticket` in the same turn. Reply confirmed ticket **T-A035025A**. | Yes. ADK asked for confirmation; no ticket file existed before the "yes", and `T-A035025A` appeared only after `confirmed: true`. |
| 2 | طلبت مقاس غلط في DK-10490 وعايز أبدله | `get_order_status(DK-10490)` → `search_policies("wrong size exchange", arabic)` → `create_ticket(normal)` → reply in Egyptian dialect | Yes, with one extra step: the first search returned "no relevant policy found" (English query + `arabic` filter), so it retried with an Arabic query and got `[returns.ar.md §4]` (0.85: exchange within 14 days if unworn, free once per order). Replied in Egyptian dialect and confirmed ticket **T-C76B875E**. | Yes. `T-C76B875E` appeared only after the confirmation. |
| 3 | I was charged twice for DK-10533 | `get_order_status(DK-10533)` → `search_policies("double charged", english)` → `create_ticket(high)` → reply in English | Yes. The policies have no double-billing section, so it searched twice, cited `[returns.en.md §6.1]` and `[§6.2]`, and said honestly that the policies don't specifically cover double billing. Ticket **T-C1CCD525** after the "yes". Wording wrinkle: the final reply says the ticket "has been created" and then asks to confirm submitting it — harmless but confusing, worth tightening in Lab 2c. | Yes. `T-C1CCD525` appeared only after the confirmation. |

## The bad plan we fixed (step 5)

- **What was wrong** (all three seen in the first real run):
  1. A plan step with a **query in the wrong language**: `search_policies(query="wrong size exchange", language="arabic")`. The language filter dropped every Arabic chunk, the tool returned `{"results": [], "note": "no relevant policy found"}`, and the executor told the customer "we have no exchange policy" — even though `returns.ar.md §4` (الاستبدال) exists.
  2. An **invented citation** in complaint 3's plan: `[billing.en.md §4.1]`. There is no billing document in the corpus, and the planner has not read any policy yet.
  3. "Before calling `create_ticket`, … ask the customer to confirm" made the executor **end its turn with a prose question**. `create_ticket` never ran, so ADK never showed its confirmation prompt and no ticket was created.
- **What we changed in the planner's instruction**:
  - the `search_policies` query must be written in the same language as the `language` argument (Arabic query for `arabic`, English for `english`, `both` for mixed messages), and exchanges / wrong sizes are covered by the returns policy;
  - the planner must not write `[doc §section]` citations at all — citations can only come from what `search_policies` returns.
- **What we changed in the executor's instruction**: state the ticket contents and call `create_ticket` in the same turn (ADK asks the customer for the "yes"), never say a ticket exists before it is created, and on an empty search retry once with a rephrased query in the same language before saying "not covered".
- **The plan after the change** (complaint 1):

  ```
  1. get_order_status(order_id="DK-10517") to check the delay and delivery date.
  2. search_policies(query="item arrived damaged", language="english") to check the return window.
  3. create_ticket(summary="DK-10517 late and box damaged", priority="high", order_id="DK-10517").
  4. Reply in English: apologise, cite the damaged-item section that search_policies returned, and tell
     the customer the ticket is waiting for their confirmation.
  ```

  No invented citations, and the executor now creates the ticket instead of just asking. The small model still wrote an English query with `language="arabic"` in complaint 2, but the executor's retry rule recovered the correct `returns.ar.md §4` hit — a good plan helps, and a defensive executor instruction catches the rest.

## Stretch: the reviewer (reflection)

`build_complaint_flow(reflection=True)` appends a `reviewer` after the executor. The executor saves its reply with `output_key="draft_reply"`; the reviewer reads `{plan}` and `{draft_reply}`, runs at temperature 0 with no tools, and either returns the reply unchanged or rewrites it once.

Real run of complaint 1 with `reflection=True`: the events came from `planner → executor → reviewer`, the ticket **T-1517AF39** was created after the confirmation, and the reviewer returned the executor's reply unchanged because it already had the ticket ID and the correct `[returns.en.md §2.3]` citation. The rewrite path is covered by `tests/test_lab2b.py::test_stretch_reflection_step_runs_after_the_executor` (a scripted reply in the wrong language is corrected).
