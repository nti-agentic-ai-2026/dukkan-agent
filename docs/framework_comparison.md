# Lab 2c — ADK team vs LangGraph / LangChain

Team: Akram  ·  We ran: **both** LangGraph and LangChain  ·  Model: `groq/qwen/qwen3.8-27b`

All three were scored on the same 8 messages in `dukkan/routing_set.py` (English, Arabic, Egyptian and Franco-Arabic). We started on Gemini (`gemini-flash-latest`) and its free tier ran out after 20 requests/day, so every run in this table was repeated on the Groq Qwen model to keep the comparison on one model.

## Routing results on the same 8 messages

| | ADK coordinator (`run_routing.py`) | LangGraph (`comparison/langgraph_version.py --route-only`) | LangChain (`comparison/langchain_version.py`) |
| --- | --- | --- | --- |
| Routed correctly (of 8) | **8/8** | **8/8** | **6/8** |
| Messages it got wrong | none | none (one run lost T5 to a DNS error, rerun clean) | T6, T7 |
| Model calls per message (roughly) | 1 for routing; 2–4 when the specialist also answers (complaints add the planner/executor) | 1 route-only; 3–5 for a full answer (route + specialist + tools) | 1–3: it calls a tool, then answers (it has no separate routing step) |

The LangChain misses are a design difference, not a bad prompt: it has no router and owns no job. On **T6** ("courier was rude and my box was crushed") it called no tools at all and asked for an order ID, even though a complaint does not need one. On **T7** ("charged twice for DK-10533") it looked up the order, then asked "want me to open a ticket?" in prose, so `create_ticket` never ran and the approval interrupt never fired. We infer its "route" from the tools it used, so both messages stayed outside the complaints path.

## Five lines

1. **How routing is defined:** In ADK the coordinator is a tool-less agent with three sub-agents; ADK adds `transfer_to_agent` automatically and the coordinator picks by reading each specialist's `description` (we put English, Arabic and Franco examples there). In LangGraph we write a `route` node that asks the model for a structured `RouteDecision` and a `pick_specialist` conditional-edge function, so the three branches are explicit nodes. LangChain has no routing: one agent gets all four tools and its "route" can only be inferred afterwards from the tools it called.

2. **Where state lives:** ADK uses session state (`InMemorySessionService`): the planner saves `plan` with `output_key`, the executor reads it through `{plan}`, and the stretch reviewer reads `draft_reply`. LangGraph uses an explicit typed `SupportState` (`messages`, `route`, `plan`) passed between nodes and checkpointed per `thread_id` by `InMemorySaver`. LangChain only keeps the agent's message list, checkpointed per thread, with no named fields.

3. **How approval works:** ADK's `FunctionTool(..., require_confirmation=True)` turns the call into an `adk_request_confirmation` function call, and the run stops until the customer answers yes/no; `create_ticket` is written only after yes. In LangGraph the write tools call `interrupt()`, the graph pauses with its state saved by the checkpointer, and `Command(resume="approve" / "reject")` continues it. In LangChain `HumanInTheLoopMiddleware(interrupt_on={"create_ticket": True, "create_return_request": True})` pauses with `__interrupt__` action requests and resumes with `Command(resume={"decisions": [...]})` — a richer model (approve / edit / reject), but the agent has to propose the call first.

4. **How we debugged it:** In ADK we read the event stream — the coordinator's `transfer_to_agent` names the specialist, and the State tab shows `plan` and `draft_reply`. In LangGraph the graph exposes its own `route` and `plan` state, and each node is small enough to run on its own. In LangChain the final message list shows `tool_calls` and the `__interrupt__` payload shows what is waiting for approval. We also learned to separate infrastructure from routing: Gemini's free-tier quota (20 requests/day on `gemini-3.8-flash`) ran out mid-comparison, and one LangGraph pass lost T5 to a transient DNS failure — both were rerun, neither counted as a routing miss.

5. **Which we'd pick for Dukkan, and why:** ADK — the sub-agent descriptions give the cleanest routing (8/8 across four language styles) with almost no plumbing, and asking the customer to confirm is one option on the tool. LangGraph is the stronger choice when we need explicit checkpoints, replayable approvals or custom control flow, because every node and edge is ours — at the cost of ~200 lines and more moving parts. LangChain is the fastest way to prototype a single tool-using agent, but without a coordinator it owned neither complaint in this set (6/8). For Dukkan's multi-specialist support desk, we would stay with ADK and keep LangGraph as the fallback for workflows that need explicit human-in-the-loop state.
