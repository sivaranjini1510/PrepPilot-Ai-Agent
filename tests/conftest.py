import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.agent.orchestrator import Sidekick  # noqa: E402
from app.llm import MockLLM  # noqa: E402
from app.memory.store import Store  # noqa: E402

ANSWERS = {"role": "software engineer", "timeline": "6 weeks", "level": "intermediate",
           "weak_areas": "recursion and hash maps", "hours_per_day": "2"}


class Clock:
    def __init__(self):
        self.day = 0

    def __call__(self):
        return datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(days=self.day)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(clock):
    return Store(":memory:", clock=clock)


@pytest.fixture
def sk(store):
    return Sidekick(store, MockLLM())


def run_session(sk, user, goal, tags=None, text="", answers=ANSWERS):
    r = sk.start(user, goal)
    sid = r["session_id"]
    if r["phase"] == "clarify":
        sk.answer_clarifications(sid, answers)
    ids = []
    for _ in range(5):
        m = sk.deliver_stage(sid)
        ids.append(m["id"])
        sk.submit_feedback(user, sid, m["id"], -1 if tags else 1, tags or [], text)
        sk.complete_stage(sid)
    return sid, ids, sk.finish(sid)
