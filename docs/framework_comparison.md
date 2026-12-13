# Lab 2c — ADK team vs LangGraph / LangChain

Team: Radwa ELReedy ·  We ran: LangGraph / LangChain (circle one)  ·  Model: groq/openai/gpt-oss-120b

## Routing results on the same 8 messages

| Metric | ADK coordinator (`run_routing.py`) | LangGraph | LangChain |
| --- | --- | --- | --- |
| Routed correctly (of 8) | 8/8 | 8/8 | 6/8 |
| Messages it got wrong | none | none | T6 and T7: apologised and asked "do you want a ticket?" but did not call create_ticket, so it was scored "none" (partly a scoring artifact) |
| Model calls per message (roughly) | 2-3: coordinator, then specialist (plus tool result); more for complaints (planner + executor) | 2-4: router node, then specialist node with tools; complaints runs plan then execute | 1-3: one agent loops over tools, then replies |

Models: all three on groq/openai/gpt-oss-120b



## Five lines
1. **How routing is defined:** ADK: a coordinator with sub_agents that reads each specialist's description (with Arabic and Franco examples) and calls transfer_to_agent; LangGraph: an explicit graph with a router node and edges; LangChain: no routing, one agent holds all four tools and decides alone.
2. **Where state lives:** ADK: session state (current_order, plan) shared by the agents; LangGraph: a state object passed between nodes; LangChain: the message list saved per thread by a checkpointer.
3. **How approval works:** ADK: FunctionTool(..., require_confirmation=True) shows "Approval requested" before create_ticket or create_return_request; LangChain: HumanInTheLoopMiddleware pauses until a person approves (y/n in --chat).
4. **How we debugged it:** ADK web showed the State tab, events and traces (transfer_to_agent, plan, tool calls); the LangGraph and LangChain scripts only print a score table, so we had to guess causes (a Groq rate limit first looked like a routing error).
5. **Which we'd pick for Dukkan, and why:** ADK, because specialists with example descriptions routed 8/8 reliably, confirmation is built in, and the web UI makes debugging easy; a single LangChain agent scored 6/8 and skipped create_ticket on complaints.
