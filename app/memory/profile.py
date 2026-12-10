"""Learning Profile: what the sidekick has learned about this user."""
from .rule_engine import get_active_rules

PLAIN = {
    "length:short": "Prefers short answers", "length:detailed": "Prefers detailed answers",
    "examples:more": "Learns best from worked examples", "examples:fewer": "Prefers conceptual explanations",
    "difficulty:harder": "Wants interview-level difficulty", "difficulty:easier": "Prefers a gentler pace",
    "format:quiz_first": "Likes to be quizzed before the explanation", "format:explain_first": "Likes explanations first",
    "tone:casual": "Prefers a casual tone", "tone:formal": "Prefers a formal tone",
}


def build_profile(store, uid):
    rules = get_active_rules(store, uid)
    mastery = store.get_mastery(uid)
    return {
        "user": uid,
        "sessions": len(store.user_sessions(uid)),
        "facts": store.get_facts(uid),
        "rules": [{"id": r["id"], "key": f"{r['dim']}:{r['value']}", "summary": PLAIN[f"{r['dim']}:{r['value']}"],
                   "instruction": r["text"], "confidence": r["effective"], "evidence_count": len(r["evidence"]),
                   "evidence": r["evidence"]} for r in rules],
        "mastery": {t: {"level": m["level"], "score": round(m["score"], 2)} for t, m in mastery.items()},
        "weak_topics": [t for t, m in mastery.items() if m["level"] == "weak"],
    }


def level_from_score(score):
    return "strong" if score >= 0.8 else ("ok" if score >= 0.5 else "weak")


def update_mastery(store, uid, topic, ratio):
    old = store.get_mastery(uid).get(topic)
    score = ratio if not old else 0.5 * old["score"] + 0.5 * ratio
    store.upsert_mastery(uid, topic, level_from_score(score), score)
    return score
