# Lab 2b notes — plan-and-execute complaints

Team: Rawan Tarek  ·  Model: [your DUKKAN_MODEL]

For each complaint, copy the plan from session state (ADK web: the **State** tab, key `plan`) and note what the executor did (the **Trace** / **Events** tab).

| # | Complaint | Plan (short) | Did the executor follow it? | Ticket only after "yes"? |
| --- | --- | --- | --- | --- |
| 1 | DK-10517 is late and the box arrived damaged | get_order_status, search_policies (damage and shipping delay), propose create_ticket (high), reply | Yes for the lookup, policy and reply; cited [returns.en.md §2.3] and [shipping.en.md §4] | No ticket created: it asked in text instead of calling create_ticket |
| 2 | طلبت مقاس غلط في DK-10490 وعايز أبدله | get_order_status, search_policies (exchange, wrong size), propose create_ticket (normal), reply in Egyptian dialect | Yes; replied in Egyptian dialect and cited [returns.en.md §4] | No ticket created: my "yes" started a new plan with no context |
| 3 | I was charged twice for DK-10533 | get_order_status, search_policies (billing, duplicate charge), propose create_ticket (high), reply | Yes; no refund attempted | No ticket created: it asked in text, and no file appeared in data/tickets/ |

## The bad plan we found (step 5)

- What was wrong (an invented tool? a skipped check? too many steps?): The plans used only real tools, but the last step said "propose create_ticket and wait for the customer's yes". The executor asked for confirmation in plain text instead of calling create_ticket, so the ADK confirmation never appeared and no ticket was written. The workflow also re-runs the planner on every message without earlier turns, so a plain "yes" produced a plan with no context ("I need a customer complaint"). The reply for complaint 3 also stretched a refund policy ([returns.en.md §6.1]) to cover a double charge that the policies don't mention.