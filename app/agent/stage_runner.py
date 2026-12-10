"""Deliver ONE stage at a time and track its status."""
from app.memory import rule_engine
from app.safety import guardrails
from . import prompts


def deliver(store, llm, session, goal=None):
    plan, idx, uid, sid = session["plan"], session["current_stage"], session["user_id"], session["id"]
    stage = plan[idx]
    existing = [m for m in store.get_messages(sid, "stage") if m["meta"].get("stage") == stage["name"]]
    if stage["status"] == "delivered" and existing:
        return existing[-1]
    facts, mastery = store.get_facts(uid), store.get_mastery(uid)
    rules = rule_engine.get_active_rules(store, uid)
    system = prompts.build_system(facts, rules, mastery)
    user_msg = prompts.stage_prompt(stage, goal or session["goal"], facts)
    text, ok = guardrails.safe_generate(llm, [{"role": "user", "content": user_msg}], system)
    mid = store.add_message(sid, uid, "assistant", "stage", text, rules_applied=[r["id"] for r in rules],
                            meta={"stage": stage["name"], "topic": stage["topic"], "stage_index": idx,
                                  "rule_keys": [f"{r['dim']}:{r['value']}" for r in rules], "fallback": not ok})
    stage["status"] = "delivered"
    store.update_session(sid, plan=plan)
    return store.get_message(mid)


def complete(store, session):
    plan, idx = session["plan"], session["current_stage"]
    plan[idx]["status"] = "done"
    nxt = idx + 1
    store.update_session(session["id"], plan=plan, current_stage=nxt,
                         phase="feedback" if nxt >= len(plan) else "guided")
    return nxt
