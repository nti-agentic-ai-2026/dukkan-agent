
## Lab 2b notes — plan-and-execute complaints

Team: Radwa ELReedy · Model: gemini-3.5-flash-lite

For each complaint, copy the plan from session state (ADK web: the **State** tab, key `plan`) and note what the executor did (the **Trace** / **Events** tab).

| # | Complaint | Plan (short) | Did the executor follow it? | Ticket only after "yes"? |
|---|-----------|--------------|-----------------------------|--------------------------|
| 1 | &lrm;DK-10517 is late and the box arrived damaged | &lrm;1) get_order_status 2) search_policies 3) create_ticket 4) reply in English | &lrm;Yes: all 4 steps in order, one-line ticket summary before create_ticket, citations in the reply | &lrm;Yes: ADK paused for "Approval requested", the ticket T-B1C0A63A was created only after Approved |
| 2 | <bdi>طلبت مقاس غلط في DK-10490 وعايز أبدله</bdi> | &lrm;1) get_order_status 2) search_policies 3) create_ticket 4) reply in Egyptian dialect | &lrm;Mostly: steps in order, but search_policies was called twice | &lrm;Yes: Approval requested first, ticket T-29FF2A47 created only after Approved |
| 3 | &lrm;I was charged twice for DK-10533 | &lrm;1) get_order_status (look up the order) 2) create_ticket asking staff to investigate the double charge 3) reply in English, no refund promise | &lrm;Yes: steps in order, one-line ticket summary before create_ticket, no policy citation needed | &lrm;Yes: Approval requested first, ticket T-0731663A created only after Approved |

The bad plan we fixed (step 5)

* What was wrong (an invented tool? a skipped check? too many steps?): The plan said get_order_status would "verify the charges" and that a ticket would "process a refund", but no tool can do either.
* What we changed in the planner's instruction: Added that get_order_status can't show payments and no tool can issue refunds, so billing problems go to staff via a ticket.
* The plan after the change: 1. get_order_status 2. create_ticket asking staff to investigate 3. reply in English with no refund promise.
