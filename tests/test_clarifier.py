from app.agent import clarifier


def test_vague_goal_asks_questions():
    info = clarifier.analyze("help me prepare for interviews", clarifier.extract_slots("help me prepare for interviews"))
    assert info["vague"] and 3 <= len(info["questions"]) <= 5


def test_specific_goal_skips_questions():
    goal = ("I'm an intermediate software engineer, 6 weeks left, 2 hours a day, "
            "weak in dynamic programming. Help me prepare.")
    slots = clarifier.extract_slots(goal)
    assert set(slots) == set(clarifier.SLOTS)
    assert clarifier.analyze(goal, slots)["questions"] == []


def test_memory_removes_questions():
    facts = {s: "x" for s in clarifier.SLOTS}
    assert clarifier.analyze("help me prepare", facts)["questions"] == []


def test_only_missing_slots_asked():
    slots = clarifier.extract_slots("data analyst interview in 3 weeks")
    asked = [q["slot"] for q in clarifier.analyze("x", slots)["questions"]]
    assert "role" not in asked and "timeline" not in asked
