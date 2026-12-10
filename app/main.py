"""FastAPI entry point.  Run: uvicorn app.main:app --reload"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app import config
from app.agent.orchestrator import Sidekick
from app.explain import session_diff, why
from app.feedback import collector
from app.llm import get_llm
from app.memory import profile
from app.memory.store import Store


class StartReq(BaseModel):
    user_id: str
    goal: str


class AnswersReq(BaseModel):
    answers: dict[str, str]


class QuizReq(BaseModel):
    topic: str
    correct: int
    total: int


class ChatReq(BaseModel):
    text: str


class GradeReq(BaseModel):
    quiz_id: int
    answers: list[str]


class FeedbackReq(BaseModel):
    user_id: str
    session_id: int
    message_id: int | None = None
    thumb: int = 0
    tags: list[str] = []
    text: str = ""


def create_app(sidekick: Sidekick | None = None) -> FastAPI:
    sk = sidekick or Sidekick(Store(config.db_path()), get_llm())
    api = FastAPI(title="PrepPilot Sidekick API")

    @api.get("/health")
    def health():
        return {"ok": True, "llm": sk.llm.name}

    @api.post("/sessions")
    def start(req: StartReq):
        return sk.start(req.user_id, req.goal)

    @api.post("/sessions/{sid}/clarifications")
    def answers(sid: int, req: AnswersReq):
        try:
            return sk.answer_clarifications(sid, req.answers)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/sessions/{sid}/stage/next")
    def next_stage(sid: int):
        m = sk.deliver_stage(sid)
        if m is None:
            raise HTTPException(409, "All stages delivered")
        return m

    @api.post("/sessions/{sid}/stage/complete")
    def complete(sid: int):
        try:
            return {"current_stage": sk.complete_stage(sid)}
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/sessions/{sid}/quiz")
    def quiz(sid: int, req: QuizReq):
        return {"score": sk.record_quiz(sid, req.topic, req.correct, req.total)}

    @api.post("/sessions/{sid}/chat")
    def chat(sid: int, req: ChatReq):
        try:
            return sk.chat(sid, req.text)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/sessions/{sid}/quiz/generate")
    def quiz_generate(sid: int):
        try:
            return sk.generate_quiz(sid)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/sessions/{sid}/quiz/grade")
    def quiz_grade(sid: int, req: GradeReq):
        return sk.grade_quiz(sid, req.quiz_id, req.answers)

    @api.post("/feedback")
    def feedback(req: FeedbackReq):
        return {"id": collector.record(sk, req.user_id, req.session_id, req.message_id, req.thumb, req.tags, req.text)}

    @api.post("/sessions/{sid}/finish")
    def finish(sid: int):
        try:
            return sk.finish(sid)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.get("/users/{uid}/profile")
    def get_profile(uid: str):
        return profile.build_profile(sk.store, uid)

    @api.get("/messages/{mid}/why")
    def get_why(mid: int):
        r = why.explain_message(sk.store, mid)
        if not r:
            raise HTTPException(404, "message not found")
        return r

    @api.get("/users/{uid}/diff")
    def diff(uid: str, a: int, b: int):
        return session_diff.compare(sk.store, a, b)

    @api.get("/users/{uid}/export")
    def export(uid: str):
        return sk.store.export_user(uid)

    @api.delete("/users/{uid}")
    def forget(uid: str):
        sk.store.forget_user(uid)
        return {"deleted": uid}

    return api


app = create_app()
