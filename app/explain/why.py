"""'Why did my sidekick behave this way?' -> cite rules and the feedback that created them."""

from app.memory.rule_engine import TAG_SIGNALS, signals_from_feedback  # noqa: E402

BEHAVIOUR = {
    "length:short": "kept the answer short", "length:detailed": "gave a detailed answer",
    "examples:more": "added worked examples", "examples:fewer": "skipped examples",
    "difficulty:harder": "raised the difficulty", "difficulty:easier": "lowered the difficulty",
    "format:quiz_first": "opened with a quiz", "format:explain_first": "explained before quizzing",
    "tone:casual": "used a casual tone", "tone:formal": "used a formal tone",
}


def explain_message(store, message_id):
    msg = store.get_message(message_id)
    if not msg:
        return None
    items = []
    for rid in msg["rules_applied"]:
        r = store.get_rule(rid)
        if not r:
            continue
        key = f"{r['dim']}:{r['value']}"
        ev = []
        for fid in r["evidence"]:
            f = store.get_feedback(fid=fid)
            if f:
                f = f[0]
                ev.append({"feedback_id": fid, "session_id": f["session_id"], "tags": f["tags"],
                           "text": f["text"], "thumb": f["thumb"]})
        relevant = {t for t, v in TAG_SIGNALS.items() if v == (r["dim"], r["value"])}
        per_session, confirmations = {}, 0
        for e in ev:
            label = next((t for t in e["tags"] if t in relevant), None) or (f'"{e["text"]}"' if (r["dim"], r["value"]) in signals_from_feedback(e) else None)
            if label is None:
                confirmations += 1
                continue
            per_session.setdefault(e["session_id"], {}).setdefault(label, 0)
            per_session[e["session_id"]][label] += 1
        because = "; ".join(f"session {s}: " + ", ".join(f"{l} x{c}" if c > 1 else l for l, c in d.items())
                            for s, d in sorted(per_session.items()))
        items.append({"rule_id": rid, "rule": key, "behaviour": BEHAVIOUR[key], "confidence": r["confidence"],
                      "evidence": ev, "narrative": f"I {BEHAVIOUR[key]} because you told me ({because})"
                      + (f", and {confirmations} later thumbs-up/down confirmed it." if confirmations else ".")})
    summary = ("No learned preferences were applied yet (first interactions use defaults)."
               if not items else " ".join(i["narrative"] for i in items))
    return {"message_id": message_id, "stage": msg["meta"].get("stage"), "applied": items, "summary": summary}
