# Lab 2b notes — plan-and-execute complaints

Team: ____  ·  Model: groq/openai/gpt-oss-20b

For each complaint, copy the plan from session state (ADK web: the **State** tab, key `plan`) and note what the executor did (the **Trace** / **Events** tab).

| # | Complaint | Plan (short) | Did the executor follow it? | Ticket only after "yes"? |
| --- | --- | --- | --- | --- |
| 1 | DK-10517 is late and the box arrived damaged | 1. get_order_status DK-10517 → 2. search_policies "late and the box arrived damaged" (english) → 3. create_ticket, customer must agree → 4. reply in English with citations | Yes, in order: get_order_status, search_policies, then create_ticket. The reply gave the status (delayed, expected 2026-11-26) and cited two policies: late deliveries [shipping.en.md §4] and damaged items [returns.en.md §2.3]. | Yes. ADK showed "Approval requested"; the ticket (T-AEEBAD41) was created only after approval. |
| 2 | طلبت مقاس غلط في DK-10490 وعايز أبدله | 1. get_order_status DK-10490 → 2. search_policies "طلبت مقاس غلط وعايز أبدله" (egyptian) → 3. reply in Egyptian dialect with the exchange steps | Yes, in order. Order delivered on 2026-11-14. The reply was in Egyptian dialect and gave the exchange rule (within 14 days, one free exchange per order) with [returns.ar.md §4]. | No ticket needed: the policy covers the exchange, so the planner correctly left create_ticket out. |
| 3 | I was charged twice for DK-10533 | 1. get_order_status DK-10533 → 2. search_policies "I was charged twice for DK-10533" (english) → 3. create_ticket, customer must agree → 4. reply in English | Yes, in order. The plan's reply step contained an invented policy ("duplicate charges are refunded within 7 days"); the executor noticed that search_policies found no such policy and refused to use the invented citation. No refund attempted. | Yes. ADK showed "Approval requested" with the ticket details; the ticket was created only after approval. |



### Fix 1: wrong language and a weak policy query (complaint 2)

- **What was wrong:** the first plan was `search_policies: exchange policy (language: arabic)` followed by "Reply in Arabic". It had two problems:
  1. **Wrong language style:** the customer wrote in Egyptian dialect (عايز), but the plan said arabic, so the reply came out in formal Arabic.
  2. **Weak query:** the planner shortened the customer's question to two English keywords. Searched against Arabic-only chunks, the best score fell below the threshold, so search_policies returned nothing and the agent wrongly said there was no exchange policy.
- **What i changed in the planner's instruction:**
  - Added a rule for choosing the language value from how the customer writes (Egyptian words such as عايز, ازاي, ليه, دلوقتي mean egyptian; Arabic in Latin letters means franco).
  - Added a rule to use the customer's own words as the search_policies query, without translating or shortening them.
  - Added an Egyptian example plan that uses the customer's own words.
- **The plan after the change:**
  1. get_order_status for DK-10490.
  2. search_policies: "طلبت مقاس غلط وعايز أبدله" (language: egyptian).
  3. Reply in Egyptian dialect with the order status and the exchange steps, citing the policy as [doc section].

  The search then found [returns.ar.md §4], and the reply was in Egyptian dialect.

### Fix 2: the ticket was never created after "yes"

- **What was wrong:** the executor asked "Please confirm" in plain text instead of calling create_ticket, so ADK's confirmation prompt (require_confirmation=True) never appeared. When the customer replied "yes", that message started a new run from START. The planner received only "yes", had no complaint to plan, and asked for the complaint details again.
- **What i changed in the executor's instruction:** when the plan reaches create_ticket, the executor writes one line saying what the ticket will contain and then calls create_ticket in the same turn. It does not ask for confirmation itself, because the system shows the confirmation prompt.
- **Result after the change:** complaints 1 and 3 showed "Approval requested", and each ticket was created only after approval (complaint 1: T-AEEBAD41).

### Fix 3: the planner wrote the reply and invented a policy (complaint 3)

- **What was wrong:** the planner wrote the full reply text into the plan, including a policy that does not exist ("duplicate charges are refunded within 7 days [doc section]"), before any search was run. The executor caught it: search_policies found nothing about duplicate charges, so it refused to use the invented citation.
- **What i changed in the planner's instruction:** the last step now only says what the reply should cover. The plan must never contain the reply text or any policy fact, because policy facts come only from search_policies when the plan runs.
- **Lesson:** the executor's grounding rule worked as a second line of defense, but the plan itself should not contain facts.

## Stretch: reflection step

Added a reviewer agent after the executor. The executor saves its reply under `draft_reply`; the reviewer's instruction holds `{plan}` and `{draft_reply}` and checks the reply against the plan and the customer's language. It revises the reply at most once (it runs a single time, with no loop back). The edges are ("START", planner, executor, reviewer) when COMPLAINTS_REFLECTION=true. `pytest tests/test_lab2b.py`: 5 passed.