"""Thin API for recording feedback per message and per session."""
from app.memory.rule_engine import TAG_SIGNALS

AVAILABLE_TAGS = sorted(TAG_SIGNALS)


def record(sidekick, user_id, session_id, message_id, thumb=0, tags=None, text=""):
    tags = [t for t in (tags or []) if t in TAG_SIGNALS]
    return sidekick.submit_feedback(user_id, session_id, message_id, thumb, tags, text)


def record_session_feedback(sidekick, user_id, session_id, rating, text=""):
    """Session-level feedback is stored against message_id=None."""
    return sidekick.submit_feedback(user_id, session_id, None, 1 if rating >= 4 else -1 if rating <= 2 else 0, [], text)
