from app.agent import planner


def test_plan_has_five_stages_in_order():
    plan = planner.build_plan({"role": "software engineer", "timeline": "6 weeks", "hours_per_day": "2",
                               "weak_areas": "recursion"}, {})
    assert [s["name"] for s in plan] == planner.STAGE_NAMES
    assert plan[2]["topic"] == "Recursion & DP"  # stated weak area is prioritised
    assert all(s["status"] == "pending" for s in plan)


def test_mastery_reorders_topics():
    mastery = {"SQL": {"level": "strong"}, "Statistics": {"level": "weak"}}
    topics = planner.prioritise_topics({"role": "data analyst"}, mastery)
    assert topics[0] == "Statistics"


def test_weeks_parsing():
    assert planner.weeks_from("2 months") == 8 and planner.weeks_from("10 days") == 2
