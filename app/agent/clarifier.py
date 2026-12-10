"""ASK BEFORE ASSUMING: detect what is missing from the request and ask only about that."""
import re

from app.llm.json_util import ask_json, is_real

SLOTS = ["role", "timeline", "level", "weak_areas", "hours_per_day"]
QUESTIONS = {
    "role": "What exactly are you preparing for or want to learn (e.g. software engineer interviews, IELTS, SQL)?",
    "timeline": "How much time do you have before the interview (e.g. 6 weeks)?",
    "level": "How would you rate your current level: beginner, intermediate or advanced?",
    "weak_areas": "Which topics feel weakest right now (e.g. recursion, SQL joins)?",
    "hours_per_day": "How many hours per day can you realistically study?",
}
ROLES = {
    "software engineer": ["software", "sde", "swe", "developer", "programmer", "backend", "frontend", "coding"],
    "data analyst": ["data analyst", "analytics", "analyst", "data scien"],
    "general": ["product manager", "consult", "marketing", "hr "],
}
TOPICS_BY_ROLE = {
    "software engineer": ["Arrays & Strings", "Hash Maps", "Recursion & DP", "System Design Basics", "Behavioral (STAR)"],
    "data analyst": ["SQL", "Statistics", "Hash Maps", "Behavioral (STAR)"],
    "general": ["Behavioral (STAR)", "System Design Basics"],
}
TOPIC_KEYWORDS = {
    "Recursion & DP": ["dp", "recurs", "dynamic"], "Hash Maps": ["hash", "map", "dict"],
    "Arrays & Strings": ["array", "string", "pointer", "window"], "System Design Basics": ["system design", "design", "scal"],
    "Behavioral (STAR)": ["behavio", "star", "hr", "soft"], "SQL": ["sql", "join", "query"],
    "Statistics": ["stat", "probab", "a/b"],
}


def extract_slots(text: str) -> dict:
    t, out = (text or "").lower() + " ", {}
    for role, kws in ROLES.items():
        if any(k in t for k in kws):
            out["role"] = role
            break
    m = re.search(r"(\d+)\s*(day|week|month)s?", t)
    if m:
        out["timeline"] = f"{m.group(1)} {m.group(2)}s"
    m = re.search(r"\b(beginner|intermediate|advanced)\b", t)
    if m:
        out["level"] = m.group(1)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", t)
    if m:
        out["hours_per_day"] = m.group(1)
    m = re.search(r"(?:weak|struggle|bad)\s*(?:in|at|on|with)\s+([^.;\n]+)", t)
    if m:
        out["weak_areas"] = m.group(1).strip()
    return out


def match_topics(text: str, role: str = "software engineer") -> list[str]:
    t = (text or "").lower()
    found = [topic for topic, kws in TOPIC_KEYWORDS.items() if any(k in t for k in kws)]
    return found or []


LEVELS = {"beginner", "intermediate", "advanced"}


def llm_extract(llm, text: str) -> dict:
    """Understand free-form goals for ANY domain. Returns only what the user actually stated."""
    if not is_real(llm):
        return {}
    obj = ask_json(llm, "Extract details from the user's message. JSON keys: role (what they are preparing for or "
                        "learning, short phrase), timeline (e.g. '6 weeks'), level (beginner|intermediate|advanced), "
                        "weak_areas (comma-separated topics they struggle with), hours_per_day (number). "
                        "Use null for anything NOT explicitly stated. Never guess.\n"
                        f"<user_content>{text}</user_content>")
    if not isinstance(obj, dict):
        return {}
    out = {}
    for k in SLOTS:
        v = obj.get(k)
        if v in (None, "", "null", "unknown"):
            continue
        v = str(v).strip()
        if k == "level" and v.lower() not in LEVELS:
            continue
        if k == "hours_per_day":
            m = re.search(r"\d+(?:\.\d+)?", v)
            if not m:
                continue
            v = m.group()
        out[k] = v.lower() if k == "level" else v
    return out


def llm_questions(llm, goal: str, missing: list[str], facts: dict) -> list[dict]:
    base = [{"slot": s, "question": QUESTIONS[s]} for s in missing[:5]]
    if not is_real(llm) or not base:
        return base
    obj = ask_json(llm, "The user wants help with the goal below. Write ONE short, friendly, specific follow-up "
                        f"question for each missing slot: {missing[:5]}. Known so far: {facts}.\n"
                        f"<user_content>{goal}</user_content>\n"
                        'JSON: {"questions":[{"slot":"<slot>","question":"<text>"}]}')
    got = {q.get("slot"): q.get("question") for q in (obj or {}).get("questions", [])
           if isinstance(obj, dict) and isinstance(q, dict)}
    return [{"slot": b["slot"], "question": got.get(b["slot"]) or b["question"]} for b in base]


def analyze(goal: str, facts: dict, llm=None) -> dict:
    """facts = long-term memory (already includes anything extracted from the goal)."""
    missing = [s for s in SLOTS if not facts.get(s)]
    qs = llm_questions(llm, goal, missing, facts) if llm else [{"slot": s, "question": QUESTIONS[s]} for s in missing[:5]]
    return {"known": {s: facts[s] for s in SLOTS if facts.get(s)}, "missing": missing,
            "vague": bool(missing), "questions": qs}


def normalize_answer(slot: str, answer: str) -> str:
    answer = (answer or "").strip()
    if not answer:
        return ""
    if slot == "role":
        return extract_slots(answer).get("role", answer.lower() or "general")
    if slot == "timeline":
        return extract_slots(answer).get("timeline", "")
    if slot == "level":
        return extract_slots(answer).get("level", "")
    if slot == "hours_per_day":
        m = re.search(r"\d+(?:\.\d+)?", answer)
        return m.group() if m else ""
    return answer
