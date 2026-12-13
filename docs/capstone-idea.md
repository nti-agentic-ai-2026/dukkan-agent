# Capstone idea — one page

Team: ____  ·  Members and roles: ____  ·  Option (A–E): ____

Keep it small and specific. "An assistant for all Egyptian government services" is too big; "answers questions about three public university admission documents, in Arabic and English, with citations" is right. Use synthetic or public data only.

## 1. The problem and the user
- Who uses it, and for what task?
- What does a good answer or action look like for them? One example conversation, in their language.

## 2. What the agent does
- Inputs it receives:
- Outputs or actions it produces:
- What it must never do on its own (anything that sends, deletes or changes records waits for a person):

## 3. Required parts (where each one goes in your design)

| Part | Our plan |
| --- | --- |
| Two or more tools (name, what each does, read-only or writes) | |
| Memory or RAG (what is stored or searched, which documents) | |
| A guardrail and its red-team tests (which attacks, which layer stops them) | |
| Tracing (ADK web traces, Langfuse in Session 4) | |
| A 10-case evaluation set (what you score: retrieval, answers, routing, tool choice) | |
| A Docker image and a README (how someone else runs it) | |

## 4. Data
- Where the data comes from (synthetic, public dataset, documents you write):
- Languages in the test data (English, Arabic, Egyptian dialect, Franco-Arabic):

## 5. Plan
| Sprint | By | Goal |
| --- | --- | --- |
| 1 | Session 2 (checkpoint 1) | This page agreed; repo created; first tool working |
| 2 | Session 3 (checkpoint 2) | End-to-end flow; evaluation set; guardrail |
| 3 | Session 4 (demo day) | Red-team results, tracing, Docker image, README, 12-minute demo |

## 6. Biggest risk and our fallback
