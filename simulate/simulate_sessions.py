"""Runs 5 scripted sessions with a synthetic persona and saves evidence to /evidence.

The persona ("Aarav") wants: short answers, worked examples, interview-level difficulty,
a casual tone and quiz-first. It judges each response honestly and gives feedback
exactly as a real user would. The sidekick starts with NO knowledge of these preferences.
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.agent.orchestrator import Sidekick  # noqa: E402
from app.explain import session_diff, why  # noqa: E402
from app.llm import MockLLM  # noqa: E402
from app.memory import profile  # noqa: E402
from app.memory.store import Store  # noqa: E402

EVIDENCE = ROOT / "evidence"
GOAL = "Help me prepare for interviews"
ANSWERS = {"role": "software engineer", "timeline": "6 weeks", "level": "intermediate",
           "weak_areas": "recursion, dp and hash maps", "hours_per_day": "2"}
TRUE_SKILL = {"Recursion & DP": 0.3, "Hash Maps": 0.5, "Arrays & Strings": 0.85, "System Design Basics": 0.5,
              "Behavioral (STAR)": 0.6}
MAX_WORDS = 90


def persona_feedback(text, rule_keys):
    """Returns (thumb, tags, free_text) - a realistic reaction to one response."""
    tags, words = [], len(text.split())
    if words > MAX_WORDS:
        tags.append("too_long")
    if not re.search(r"^Example \d", text, re.M):
        tags.append("need_examples")
    if "difficulty:harder" not in rule_keys:
        tags.append("too_basic")
    if "tone:casual" not in rule_keys:
        tags.append("too_formal")
    note = "I'd rather be quizzed first, then explained." if "format:quiz_first" not in rule_keys else ""
    return (-1 if tags or note else 1), tags, note


def main():
    EVIDENCE.mkdir(exist_ok=True)
    day = [0]
    base = datetime(2025, 3, 1, tzinfo=timezone.utc)
    store = Store(":memory:", clock=lambda: base + timedelta(days=day[0]))
    sk = Sidekick(store, MockLLM())
    user, sids, transcript = "aarav", [], ["# Simulated sessions (synthetic persona: Aarav)\n"]

    for n in range(1, 6):
        day[0] = (n - 1) * 2
        r = sk.start(user, GOAL)
        sid = r["session_id"]
        sids.append(sid)
        transcript.append(f"\n## Session {n} (day {day[0]})\n")
        if r["phase"] == "clarify":
            transcript.append(f"**Sidekick asked {len(r['questions'])} clarifying questions:**\n")
            transcript += [f"- {q['question']}" for q in r["questions"]]
            sk.answer_clarifications(sid, ANSWERS)
        else:
            transcript.append("**Sidekick asked 0 questions** (remembered the answers from earlier sessions).")
        for stage_i in range(5):
            m = sk.deliver_stage(sid)
            thumb, tags, note = persona_feedback(m["content"], m["meta"]["rule_keys"])
            sk.submit_feedback(user, sid, m["id"], thumb, tags, note)
            transcript.append(f"\n### Stage {stage_i+1}: {m['meta']['stage']}  "
                              f"(rules applied: {m['meta']['rule_keys'] or 'none'})\n\n{m['content']}\n\n"
                              f"> Persona feedback: {'👍' if thumb > 0 else '👎'} tags={tags} note={note!r}")
            if m["meta"]["stage"] == "Practice":
                skill = min(0.95, TRUE_SKILL.get(m["meta"]["topic"], 0.5) + 0.12 * (n - 1))
                sk.record_quiz(sid, m["meta"]["topic"], round(skill * 5), 5)
            sk.complete_stage(sid)
        fin = sk.finish(sid)
        transcript.append(f"\n**Rules learned after session {n}:** " +
                          (", ".join(f"{r['key']} ({r['confidence']:.2f})" for r in fin["profile"]["rules"]) or "none"))

    metrics = {f"session_{i+1}": session_diff.session_metrics(store, s) for i, s in enumerate(sids)}
    diff = session_diff.compare(store, sids[0], sids[-1])
    last_stage = store.get_messages(sids[-1], "stage")[0]
    explanation = why.explain_message(store, last_stage["id"])
    prof = profile.build_profile(store, user)

    (EVIDENCE / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (EVIDENCE / "profile_after_5_sessions.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
    (EVIDENCE / "why_example.json").write_text(json.dumps(explanation, indent=2), encoding="utf-8")
    (EVIDENCE / "transcripts.md").write_text("\n".join(transcript), encoding="utf-8")
    md = ["# Session 1 vs Session 5\n", "| Metric | Session 1 | Session 5 | Change |", "|---|---|---|---|"]
    md += [f"| {r['metric']} | {r['session_a']} | {r['session_b']} | {r['delta'] if r['delta'] is not None else '-'} |" for r in diff]
    md += ["", "## Why session 5 behaved differently", "", explanation["summary"]]
    (EVIDENCE / "session_diff.md").write_text("\n".join(md), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        keys = ["avg_response_words", "clarifying_questions", "avg_examples_per_response", "difficulty_level"]
        fig, ax = plt.subplots(1, 4, figsize=(14, 3.4))
        for a, k in zip(ax, keys):
            vals = [metrics[f"session_{i}"][k] for i in range(1, 6)]
            a.plot(range(1, 6), vals, marker="o", color="#2a5d9f")
            a.set_title(k.replace("_", " "), fontsize=10)
            a.set_xticks(range(1, 6)); a.set_xlabel("session"); a.grid(alpha=.3)
        fig.suptitle("PrepPilot adapts to one user across 5 sessions")
        fig.tight_layout(); fig.savefig(EVIDENCE / "session_diff.png", dpi=130)
    except Exception as e:  # noqa: BLE001
        print("chart skipped:", e)
    print("\n".join(md))
    return metrics


if __name__ == "__main__":
    main()
