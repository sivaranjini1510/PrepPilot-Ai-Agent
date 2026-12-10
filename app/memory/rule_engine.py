"""Feedback -> preference rules.

Each rule: dimension + value (e.g. length:short), human text, confidence 0-1,
evidence (feedback ids), created_at, last_reinforced_at.
* repeated feedback raises confidence; contradicting feedback lowers it
* confidence decays slowly with time; weak rules are dropped
* only the best rule per dimension, above a threshold, top-N overall, is used in prompts
"""
import re
from datetime import datetime, timezone

CATALOG = {
    ("length", "short"): "Keep answers short: 2-3 key points, no filler or pleasantries.",
    ("length", "detailed"): "Give thorough, detailed answers with full explanations.",
    ("examples", "more"): "Include concrete worked examples in every answer.",
    ("examples", "fewer"): "Avoid examples unless asked; stay conceptual.",
    ("difficulty", "harder"): "Use harder, interview-level material; skip the basics.",
    ("difficulty", "easier"): "Go gently: simpler material, use analogies.",
    ("format", "quiz_first"): "Open with a quick quiz question before explaining.",
    ("format", "explain_first"): "Explain first, quiz only afterwards.",
    ("tone", "casual"): "Use a casual, friendly tone.",
    ("tone", "formal"): "Use a formal, professional tone.",
}
TAG_SIGNALS = {
    "too_long": ("length", "short"), "too_short": ("length", "detailed"),
    "need_examples": ("examples", "more"), "liked_examples": ("examples", "more"),
    "too_many_examples": ("examples", "fewer"),
    "too_basic": ("difficulty", "harder"), "too_hard": ("difficulty", "easier"),
    "liked_quiz": ("format", "quiz_first"), "quiz_first": ("format", "quiz_first"),
    "explain_first": ("format", "explain_first"),
    "too_formal": ("tone", "casual"), "too_casual": ("tone", "formal"),
}
TEXT_SIGNALS = [
    (r"\b(shorter|brief|concise|tl;?dr|too long|too wordy)\b", ("length", "short")),
    (r"\b(more detail|in depth|elaborate|too short)\b", ("length", "detailed")),
    (r"\b(more examples?|show me examples?|worked example)", ("examples", "more")),
    (r"\b(too easy|too basic|harder|more challenging)\b", ("difficulty", "harder")),
    (r"\b(too hard|too difficult|simpler|easier)\b", ("difficulty", "easier")),
    (r"quiz(zed)? (me )?first|start with a quiz", ("format", "quiz_first")),
    (r"\b(more casual|less formal|too stiff)\b", ("tone", "casual")),
]
BOOST, CONFLICT_PENALTY, THUMB_UP, THUMB_DOWN = 0.35, 0.30, 0.05, 0.10
INITIAL, ACTIVATE_MIN, DROP_BELOW, DAILY_DECAY, TOP_N = 0.5, 0.4, 0.2, 0.97, 6


def _dt(s):
    return datetime.fromisoformat(s)


def signals_from_feedback(fb) -> list[tuple[str, str]]:
    sig = [TAG_SIGNALS[t] for t in fb.get("tags", []) if t in TAG_SIGNALS]
    for pat, s in TEXT_SIGNALS:
        if re.search(pat, fb.get("text") or "", re.I) and s not in sig:
            sig.append(s)
    return sig


def _reinforce(store, uid, dim, value, fid):
    existing = [r for r in store.get_rules(uid, active_only=False) if r["dim"] == dim and r["value"] == value]
    if existing:
        r = existing[0]
        ev = r["evidence"] + ([fid] if fid not in r["evidence"] else [])
        c = r["confidence"] + (1 - r["confidence"]) * BOOST
        store.update_rule(r["id"], confidence=round(c, 4), evidence=ev, last_reinforced=store.now(), active=1)
    else:
        store.add_rule(uid, dim, value, CATALOG[(dim, value)], INITIAL, [fid])
    for r in store.get_rules(uid):  # contradicting values in the same dimension lose confidence
        if r["dim"] == dim and r["value"] != value:
            c = r["confidence"] - CONFLICT_PENALTY
            store.update_rule(r["id"], confidence=round(max(c, 0), 4), active=int(c >= DROP_BELOW))


def llm_signals(llm, text):
    """Let the model map free-form feedback onto the known preference catalog (validated)."""
    from app.llm.json_util import ask_json
    keys = [f"{d}:{v}" for d, v in CATALOG]
    obj = ask_json(llm, f"A learner gave this feedback about a tutoring answer. Which preference signals does it clearly "
                        f"express? Choose ONLY from {keys}; return [] if none.\n<user_content>{text}</user_content>\n"
                        '{"signals": ["dimension:value"]}')
    out = []
    for k in (obj or {}).get("signals", []) if isinstance(obj, dict) else []:
        if isinstance(k, str) and ":" in k:
            d, v = k.split(":", 1)
            if (d, v) in CATALOG and (d, v) not in out:
                out.append((d, v))
    return out


def consolidate(store, uid, llm=None):
    """Turn unprocessed feedback into rule updates. Returns a change log."""
    changes = []
    for fb in store.get_feedback(uid=uid, unprocessed=True):
        sigs = signals_from_feedback(fb)
        if not sigs and fb.get("text") and llm is not None and getattr(llm, "name", "mock") != "mock":
            sigs = llm_signals(llm, fb["text"])
        for dim, val in sigs:
            _reinforce(store, uid, dim, val, fb["id"])
            changes.append({"feedback_id": fb["id"], "rule": f"{dim}:{val}", "action": "reinforce"})
        msg = store.get_message(fb["message_id"]) if fb["message_id"] else None
        applied = (msg or {}).get("rules_applied", [])
        if not sigs and fb["thumb"] and applied:  # plain thumbs adjust the rules that were in play
            for rid in applied:
                r = store.get_rule(rid)
                if r and r["active"]:
                    d = THUMB_UP if fb["thumb"] > 0 else -THUMB_DOWN
                    ev = r["evidence"] + ([fb["id"]] if fb["id"] not in r["evidence"] else [])
                    store.update_rule(rid, confidence=round(min(0.99, r["confidence"] + d * (1 if d > 0 else 1)), 4),
                                      evidence=ev, active=int(r["confidence"] + d >= DROP_BELOW))
                    changes.append({"feedback_id": fb["id"], "rule": f"{r['dim']}:{r['value']}",
                                    "action": "thumb_up" if d > 0 else "thumb_down"})
    store.mark_feedback_processed([f["id"] for f in store.get_feedback(uid=uid, unprocessed=True)])
    prune(store, uid)
    return changes


def effective_confidence(rule, now=None):
    now = now or datetime.now(timezone.utc)
    days = max((now - _dt(rule["last_reinforced"])).total_seconds() / 86400, 0)
    return rule["confidence"] * (DAILY_DECAY ** days)


def prune(store, uid):
    now = store.clock()
    for r in store.get_rules(uid):
        if effective_confidence(r, now) < DROP_BELOW:
            store.update_rule(r["id"], active=0)


def get_active_rules(store, uid, top_n=TOP_N, min_conf=ACTIVATE_MIN):
    now = store.clock()
    best = {}
    for r in store.get_rules(uid):
        r["effective"] = round(effective_confidence(r, now), 3)
        if r["effective"] >= min_conf and (r["dim"] not in best or r["effective"] > best[r["dim"]]["effective"]):
            best[r["dim"]] = r
    return sorted(best.values(), key=lambda r: -r["effective"])[:top_n]
