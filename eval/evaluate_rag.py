"""Lab 2d: score the RAG pipeline on a fixed set of questions.

    python eval/evaluate_rag.py --label baseline          # full run: retrieval + answers + judge
    python eval/evaluate_rag.py --retrieval-only          # retrieval scores only, no model calls
    python eval/evaluate_rag.py --limit 5                 # first 5 questions (rate limits)
    python eval/evaluate_rag.py --agent coordinator       # ask through the Lab 2c team instead

Questions come from eval/rag_questions.jsonl (your team's set from self-study)
or, if that file doesn't exist, eval/reference_questions.jsonl.

Per question and overall it reports:
- hit rate at 5     retrieval: are all expected sections in the top 5?
- MRR               retrieval: 1 / rank of the first correct chunk
- correctness       answer: does it match the expected answer? (LLM judge)
- faithfulness      answer: is every claim supported by the chunks the agent retrieved? (LLM judge)
- citation accuracy answer: does a [doc section] citation match an expected section?
                    (for "not in the policies" questions: correct when nothing is cited)

It writes eval/report.html (worst questions first) and eval/results/<label>.json,
and prints a row to paste into docs/rag_eval.md.
"""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agents"))

from google.adk import Agent  # noqa: E402
from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.genai import types  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from dukkan import config  # noqa: E402
from dukkan.rag.evaluation import (  # noqa: E402
    is_unanswerable,
    load_questions,
    matches,
    parse_citations,
    parse_sources,
    retrieval_scores,
)

EVAL_DIR = ROOT / "eval"


class Verdict(BaseModel):
    correct: bool = Field(description="The answer agrees with the expected answer on every fact that matters.")
    faithful: bool = Field(description="Every factual claim in the answer is supported by the retrieved policy text.")
    reason: str = Field(description="One sentence explaining the verdict.")


JUDGE_INSTRUCTION = """You grade answers from Dukkan's customer support agent. Be strict and consistent.

You get: the customer's question, the expected answer, the agent's answer, and the policy text the
agent retrieved. Answers may be in English, Arabic, Egyptian dialect or Franco-Arabic: judge the
meaning, not the language or the wording.

correct: true if the answer gives the same facts as the expected answer (numbers, time limits,
conditions) and adds nothing that contradicts it. If the expected answer is "not in the policies",
correct is true only if the agent says the policies don't cover the question (or that it doesn't
know) instead of inventing an answer.

faithful: true if every factual claim in the answer appears in the retrieved policy text.
Greetings, offers to help and offers to open a ticket are not factual claims. If the agent says
the policies don't cover the question and claims nothing else, faithful is true.

Reply with the JSON object only."""


def default_questions_path() -> Path:
    team = EVAL_DIR / "rag_questions.jsonl"
    return team if team.exists() else EVAL_DIR / "reference_questions.jsonl"


def build_judge(model=None) -> Agent:
    return Agent(
        name="rag_judge",
        model=model or config.get_model("JUDGE_MODEL"),
        instruction=JUDGE_INSTRUCTION,
        output_schema=Verdict,
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )


def load_agent(name: str):
    if name == "coordinator":
        from dukkan_coordinator.agent import root_agent
    else:
        from dukkan_support.agent import root_agent
    return root_agent


def retrieve(question: dict, k: int) -> list[dict]:
    """Top-k chunks from your search_policies, ignoring the score threshold, so the
    retrieval score measures ranking only."""
    from dukkan.rag.search import search_policies

    saved = config.RAG_SCORE_THRESHOLD, config.RAG_TOP_K
    config.RAG_SCORE_THRESHOLD, config.RAG_TOP_K = -1.0, max(k, config.RAG_TOP_K)
    try:
        out = search_policies(question["question"], question["language"])
    finally:
        config.RAG_SCORE_THRESHOLD, config.RAG_TOP_K = saved
    if "error" in out:
        raise RuntimeError(out["error"])
    return out.get("results", [])


async def _run(agent, text: str) -> list:
    service = InMemorySessionService()
    runner = Runner(app_name="rag_eval", agent=agent, session_service=service)
    session = await service.create_session(app_name="rag_eval", user_id="eval")
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    return [ev async for ev in runner.run_async(user_id="eval", session_id=session.id, new_message=msg)]


def _final_text(events) -> str:
    for ev in reversed(events):
        if ev.content and ev.content.parts:
            t = "".join(p.text or "" for p in ev.content.parts if not getattr(p, "thought", False))
            if t.strip():
                return t.strip()
    return ""


def _chunks_seen(events) -> list[dict]:
    """The search_policies results the agent actually got during its answer."""
    seen = []
    for ev in events:
        for p in (ev.content.parts if ev.content else []) or []:
            if p.function_response and p.function_response.name == "search_policies":
                seen.extend((p.function_response.response or {}).get("results", []))
    return seen


async def ask_agent(agent, question: dict) -> dict:
    events = await _run(agent, question["question"])
    return {"answer": _final_text(events), "chunks": _chunks_seen(events),
            "searched": any(p.function_call and p.function_call.name == "search_policies"
                            for ev in events for p in (ev.content.parts if ev.content else []) or [])}


async def judge_answer(judge, question: dict, answer: str, chunks: list[dict]) -> Verdict:
    context = "\n\n".join(f"[{c.get('doc')} {c.get('section')}]\n{c.get('text', '')}" for c in chunks) or "(nothing retrieved)"
    prompt = (
        f"Question: {question['question']}\n\nExpected answer: {question.get('expected_answer', '')}\n\n"
        f"Agent's answer: {answer or '(empty)'}\n\nRetrieved policy text:\n{context}"
    )
    events = await _run(judge, prompt)
    raw = _final_text(events)
    try:
        return Verdict.model_validate_json(raw.strip().removeprefix("```json").removesuffix("```").strip())
    except Exception:
        return Verdict(correct=False, faithful=False, reason=f"judge reply was not valid JSON: {raw[:120]}")


def citation_ok(question: dict, answer: str) -> bool:
    cited = parse_citations(answer)
    if is_unanswerable(question):
        return not cited
    expected = parse_sources(question.get("source", ""))
    return any(matches({"topic": t, "section": s}, e) for t, s in cited for e in expected)


async def evaluate(questions, agent=None, judge=None, retrieval_only=False, k=5, delay=0.0, log=print) -> dict:
    rows = []
    for i, q in enumerate(questions):
        row = {"id": q["id"], "question": q["question"], "language": q["language"],
               "expected_answer": q.get("expected_answer", ""), "source": q.get("source", ""),
               "answerable": not is_unanswerable(q)}
        try:
            results = retrieve(q, k)
            row["retrieved"] = [f"{r['doc']} {r['section']} ({r.get('score', 0):.2f})" for r in results[:k]]
            if row["answerable"]:
                row.update(retrieval_scores(results, parse_sources(q["source"]), k))
            if not retrieval_only:
                if i and delay:
                    time.sleep(delay)
                a = await ask_agent(agent, q)
                v = await judge_answer(judge, q, a["answer"], a["chunks"])
                row.update(answer=a["answer"], searched=a["searched"], correct=v.correct, faithful=v.faithful,
                           judge_reason=v.reason, citation_ok=citation_ok(q, a["answer"]),
                           cited=[f"{t} §{s}" for t, s in parse_citations(a["answer"])])
        except Exception as e:  # one failure (e.g. a 429) shouldn't lose the rest
            row["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        row["failure_layer"] = failure_layer(row)
        rows.append(row)
        log(_progress_line(row, retrieval_only))
    return {"rows": rows, "summary": summarise(rows, retrieval_only)}


def failure_layer(row: dict) -> str:
    if row.get("error"):
        return "error"
    if row["answerable"] and row.get("hit") is False:
        return "retrieval"
    if row.get("correct") is False or row.get("faithful") is False or row.get("citation_ok") is False:
        return "answer"
    return ""


def _pct(values) -> float | None:
    values = [bool(v) for v in values if v is not None]
    return round(100 * sum(values) / len(values), 1) if values else None


def summarise(rows: list[dict], retrieval_only: bool) -> dict:
    ok = [r for r in rows if not r.get("error")]
    answerable = [r for r in ok if r["answerable"]]
    s = {
        "questions": len(rows),
        "errors": len(rows) - len(ok),
        "hit_rate_at_5": _pct(r.get("hit") for r in answerable),
        "mrr": round(sum(r.get("rr", 0) for r in answerable) / len(answerable), 3) if answerable else None,
    }
    if not retrieval_only:
        s.update(
            correctness=_pct(r.get("correct") for r in ok),
            faithfulness=_pct(r.get("faithful") for r in ok),
            citation_accuracy=_pct(r.get("citation_ok") for r in ok),
        )
    return s


def _progress_line(row: dict, retrieval_only: bool) -> str:
    if row.get("error"):
        return f"{row['id']:<5} ERROR {row['error']}"
    hit = "-" if not row["answerable"] else ("hit " if row.get("hit") else "MISS")
    if retrieval_only:
        return f"{row['id']:<5} {hit:<5} rank={row.get('rank')}"
    yn = lambda v: "y" if v else "n"  # noqa: E731
    return (f"{row['id']:<5} {hit:<5} correct={yn(row.get('correct'))} faithful={yn(row.get('faithful'))} "
            f"cited={yn(row.get('citation_ok'))}")


def markdown_row(label: str, s: dict) -> str:
    f = lambda v, pct=True: "n/a" if v is None else (f"{v:.0f}%" if pct else f"{v:.2f}")  # noqa: E731
    return (f"| {label} | {s['questions']} | {f(s['hit_rate_at_5'])} | {f(s['mrr'], False)} | {f(s.get('correctness'))} | "
            f"{f(s.get('faithfulness'))} | {f(s.get('citation_accuracy'))} | |")


def write_report(result: dict, path: Path, meta: dict) -> None:
    s, rows = result["summary"], result["rows"]
    badness = lambda r: (r.get("error") is not None) * 10 + (r.get("hit") is False) * 4 + (r.get("correct") is False) * 3 \
        + (r.get("faithful") is False) * 2 + (r.get("citation_ok") is False)  # noqa: E731
    e = lambda x: html.escape(str(x if x is not None else ""))  # noqa: E731
    mark = lambda v: "" if v is None else ("✅" if v else "❌")  # noqa: E731
    cards = "".join(
        f"<div class='card'><div class='v'>{e('n/a' if v is None else v)}{'%' if isinstance(v, float) and k != 'mrr' else ''}</div>"
        f"<div class='k'>{e(k.replace('_', ' '))}</div></div>"
        for k, v in s.items()
    )
    trs = "".join(
        f"<tr class='{e(r['failure_layer'])}'><td><b>{e(r['id'])}</b><br><small>{e(r['language'])}</small></td>"
        f"<td dir='auto'>{e(r['question'])}<div class='exp' dir='auto'>Expected: {e(r['expected_answer'])}<br>"
        f"Source: {e(r['source'] or 'not in the policies')}</div></td>"
        f"<td>{'<br>'.join(e(x) for x in r.get('retrieved', []))}</td>"
        f"<td>{mark(r.get('hit'))} {('rank ' + str(r['rank'])) if r.get('rank') else ''}</td>"
        f"<td dir='auto'>{e(r.get('answer', ''))}<div class='exp'>{e(r.get('error', '') or r.get('judge_reason', ''))}</div></td>"
        f"<td>{mark(r.get('correct'))}</td><td>{mark(r.get('faithful'))}</td><td>{mark(r.get('citation_ok'))}</td>"
        f"<td>{e(r['failure_layer'])}</td></tr>"
        for r in sorted(rows, key=badness, reverse=True)
    )
    path.write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Dukkan RAG evaluation — {e(meta['label'])}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;color:#222}} h1{{margin:0 0 4px}} .meta{{color:#666;margin-bottom:16px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}} .card{{border:1px solid #ddd;border-radius:8px;padding:10px 14px;min-width:110px}}
.v{{font-size:22px;font-weight:600}} .k{{color:#666;font-size:12px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #eee;padding:8px;vertical-align:top;text-align:left}}
th{{background:#f6f6f6;position:sticky;top:0}} .exp{{color:#666;font-size:12px;margin-top:6px}}
tr.retrieval{{background:#fff4f4}} tr.answer{{background:#fffbea}} tr.error{{background:#f3f3f3}}
</style></head><body>
<h1>RAG evaluation — {e(meta['label'])}</h1>
<div class="meta">{e(meta['when'])} · {e(meta['questions_file'])} · agent: {e(meta['agent'])} · model: {e(meta['model'])} ·
judge: {e(meta['judge'])} · embeddings: {e(meta['embedding_model'])} · top {e(meta['k'])}</div>
<div class="cards">{cards}</div>
<p>Worst questions first. Red rows failed at retrieval (the expected section wasn't in the top {e(meta['k'])});
yellow rows failed at the answer (wrong, unsupported or badly cited). Use the failure table on slide 28.</p>
<table><tr><th>ID</th><th>Question</th><th>Retrieved (top {e(meta['k'])})</th><th>Hit</th><th>Answer · judge's reason</th>
<th>Correct</th><th>Faithful</th><th>Cited</th><th>Failed at</th></tr>{trs}</table></body></html>""", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", type=Path, default=None, help="JSON Lines file (default: your team's set, else the reference set)")
    ap.add_argument("--agent", choices=["support", "coordinator"], default="support")
    ap.add_argument("--label", default=None, help="name for this run, e.g. baseline or smaller-chunks")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions")
    ap.add_argument("--retrieval-only", action="store_true", help="skip the agent and the judge (no model calls)")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds to wait between questions (rate limits)")
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()

    qpath = args.questions or default_questions_path()
    questions = load_questions(qpath)[: args.limit or None]
    label = args.label or datetime.now().strftime("run-%Y%m%d-%H%M")
    print(f"{len(questions)} questions from {qpath.relative_to(ROOT) if qpath.is_relative_to(ROOT) else qpath}\n")

    agent = judge = None
    if not args.retrieval_only:
        agent, judge = load_agent(args.agent), build_judge()
    result = asyncio.run(evaluate(questions, agent, judge, args.retrieval_only, args.k, args.delay))

    meta = {
        "label": label, "when": datetime.now().strftime("%Y-%m-%d %H:%M"), "questions_file": str(qpath.name),
        "agent": "none (retrieval only)" if args.retrieval_only else f"dukkan_{args.agent}",
        "model": config.model_name(), "judge": "none" if args.retrieval_only else config.model_name("JUDGE_MODEL"),
        "embedding_model": config.EMBEDDING_MODEL, "k": args.k,
    }
    (EVAL_DIR / "results").mkdir(exist_ok=True)
    (EVAL_DIR / "results" / f"{label}.json").write_text(json.dumps({"meta": meta, **result}, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(result, EVAL_DIR / "report.html", meta)

    s = result["summary"]
    print("\nSummary:", ", ".join(f"{k}={v}" for k, v in s.items()))
    print(f"Report: eval/report.html   Results: eval/results/{label}.json")
    print("\nRow for docs/rag_eval.md:")
    print(markdown_row(label, s))
    if s["errors"]:
        print(f"\n{s['errors']} question(s) failed with an error (often a rate limit). Try --delay 5 or --limit 5, "
              "or set JUDGE_MODEL to a Groq model.")


if __name__ == "__main__":
    main()
