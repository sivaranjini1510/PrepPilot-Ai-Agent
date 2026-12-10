"""Per-session metrics and the Session N vs Session 1 comparison."""
import re

DIFFICULTY = {"difficulty:easier": 1, "difficulty:harder": 3}


def session_metrics(store, session_id):
    stage_msgs = store.get_messages(session_id, "stage")
    clar = store.get_messages(session_id, "clarify")
    fb = [f for f in store.get_feedback(sid=session_id) if f["thumb"]]
    n = max(len(stage_msgs), 1)
    words = [len(m["content"].split()) for m in stage_msgs]
    ex = [len(re.findall(r"^Example \d", m["content"], re.M)) for m in stage_msgs]
    keys = [set(m["meta"].get("rule_keys", [])) for m in stage_msgs]
    diffs = [next((v for k, v in DIFFICULTY.items() if k in ks), 2) for ks in keys]
    all_keys = set().union(*keys) if keys else set()
    return {
        "avg_response_words": round(sum(words) / n, 1),
        "clarifying_questions": sum(m["meta"].get("n_questions", 0) for m in clar),
        "avg_examples_per_response": round(sum(ex) / n, 2),
        "difficulty_level": round(sum(diffs) / n, 2),
        "tone": "casual" if "tone:casual" in all_keys else "formal" if "tone:formal" in all_keys else "default-formal",
        "thumbs_up_pct": round(100 * sum(1 for f in fb if f["thumb"] > 0) / len(fb), 1) if fb else None,
        "rules_applied": len(all_keys),
        "quiz_first": "format:quiz_first" in all_keys,
    }


def compare(store, a, b):
    ma, mb = session_metrics(store, a), session_metrics(store, b)
    rows = []
    for k in ma:
        d = mb[k] - ma[k] if isinstance(ma[k], (int, float)) and not isinstance(ma[k], bool) and None not in (ma[k], mb[k]) else None
        rows.append({"metric": k, "session_a": ma[k], "session_b": mb[k], "delta": round(d, 2) if d is not None else None})
    return rows
