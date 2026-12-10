"""Break the goal into stages: Diagnose -> Plan -> Learn -> Practice -> Review."""
import math
import re
from .clarifier import TOPICS_BY_ROLE, match_topics

STAGE_NAMES = ["Diagnose", "Plan", "Learn", "Practice", "Review"]


def weeks_from(timeline: str) -> int:
    m = re.search(r"(\d+)\s*(day|week|month)", timeline or "")
    if not m:
        return 4
    n, unit = int(m.group(1)), m.group(2)
    return max(1, math.ceil(n / 7) if unit == "day" else n * 4 if unit == "month" else n)


def prioritise_topics(facts: dict, mastery: dict, topics: list[str] | None = None) -> list[str]:
    topics = topics or TOPICS_BY_ROLE.get(facts.get("role", "software engineer"), TOPICS_BY_ROLE["general"])
    weak = facts.get("weak_areas", "").lower()
    stated = match_topics(weak)
    for phrase in re.split(r",|;|\band\b", weak):  # best-matching topic per stated weak area
        ptok = set(re.findall(r"[a-z0-9]+", phrase))
        scored = [(len(ptok & set(re.findall(r"[a-z0-9]+", t.lower()))), -i, t) for i, t in enumerate(topics)]
        best = max(scored, default=(0, 0, None))
        if best[0] > 0 and best[2] not in stated:
            stated.append(best[2])
    rank = {"weak": 0, "ok": 1, "strong": 2}

    pool = topics + [t for t in stated if t not in topics]

    def key(t):
        m = mastery.get(t)
        return (rank[m["level"]] if m else (0 if t in stated else 1), 0 if t in stated else 1, pool.index(t))
    return sorted(pool, key=key)


def outline(topics: list[str], weeks: int, hours: float) -> list[str]:
    per_week = max(1, math.ceil(len(topics) / weeks))
    lines = []
    for w in range(weeks):
        chunk = topics[w * per_week:(w + 1) * per_week]
        if chunk:
            lines.append(f"Week {w+1}: {', '.join(chunk)} ({hours:g}h/day)")
    return lines or [f"Week 1: {', '.join(topics)}"]


def build_plan(facts: dict, mastery: dict, topics: list[str] | None = None) -> list[dict]:
    hours = float(facts.get("hours_per_day", 1) or 1)
    topics = prioritise_topics(facts, mastery, topics)
    lines = outline(topics, weeks_from(facts.get("timeline", "")), hours)
    mins = int(min(90, max(15, hours * 60 / 4)))
    focus = topics[0]
    spec = {
        "Diagnose": (", ".join(topics), ["Answer one question per topic", "Self-rate each topic weak/ok/strong"]),
        "Plan": (focus, lines),
        "Learn": (focus, [f"Study {focus}", "Attempt the check question"]),
        "Practice": (focus, [f"Quiz on {focus}", "Report your score"]),
        "Review": (focus, ["Recap key points", "Decide what to repeat next session"]),
    }
    return [{"name": n, "topic": spec[n][0], "tasks": spec[n][1], "minutes": mins, "status": "pending",
             "topics": topics, "outline": lines} for n in STAGE_NAMES]
