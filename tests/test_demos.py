"""Instructor demos: the reflection loop stops (scripted models, no keys)."""
import json
import sys
from pathlib import Path

from dukkan.testing import ScriptedLlm, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "demos"))


def _verdict(ok, problem=""):
    return text(json.dumps({"ok": ok, "problem": problem}))


async def test_reflection_fixes_the_dialect_then_stops():
    import reflection_loop

    llm = ScriptedLlm(
        replies=[
            text("نعتذر عن التأخير، وسنتواصل مع شركة الشحن."),  # draft 1 (formal)
            _verdict(False, "item 1: customer writes Egyptian dialect; reply is formal"),
            text("آسفين جدًا على التأخير، هنكلم شركة الشحن ونرجعلك."),  # revision 1
            _verdict(True),
        ],
        requests=[],
    )
    drafter, critic = reflection_loop.build_agents(llm)
    r = await reflection_loop.reflect("الطلب بتاعي متأخر", drafter, critic, log=lambda *a: None)
    assert r["status"] == "sent" and len(r["attempts"]) == 2 and "هنكلم" in r["reply"]


async def test_reflection_hands_over_after_the_limit():
    import reflection_loop

    replies = []
    for i in range(3):
        replies += [text(f"draft {i}"), _verdict(False, "still formal")]
    llm = ScriptedLlm(replies=replies, requests=[])
    drafter, critic = reflection_loop.build_agents(llm)
    r = await reflection_loop.reflect("الطلب بتاعي متأخر", drafter, critic, max_revisions=2, log=lambda *a: None)
    assert r["status"] == "handed_to_human" and len(r["attempts"]) == 3  # first draft + 2 revisions
