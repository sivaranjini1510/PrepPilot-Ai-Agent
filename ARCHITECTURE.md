# Architecture

```
                 ┌────────────── Streamlit UI (ui/app.py) / FastAPI (app/main.py) ─────────────┐
                 │  Chat · stage tracker · feedback · Learning Profile · Session Diff · Privacy │
                 └───────────────────────────────┬──────────────────────────────────────────────┘
                                                  ▼
 user ─► guardrails.sanitize ─► Sidekick (orchestrator) ──► clarifier ─► ask only missing slots
                                   │                    ├─► planner   ─► 5 stages (weak topics first)
                                   │                    └─► stage_runner ─► LLM (safe_generate: retry→fallback)
                                   │                                          ▲ system prompt =
                                   ▼                                          │ base + facts + mastery + PREFERENCE RULES
                      ┌──────── SQLite memory ────────┐                       │
                      │ users sessions messages       │   finish_session      │
                      │ feedback ──► rule_engine ─────┼──► rules (confidence, evidence, decay)
                      │ facts  mastery                │
                      └───────────────────────────────┘
                                   │
                   explain/why.py (rule → feedback evidence)   explain/session_diff.py (metrics)
```

**Control flow of one session:** start → (clarify?) → plan → [deliver stage → user feedback → complete stage] × 5 → finish (feedback → rules).

**Why rules are applied only after `finish`:** a session is a stable experiment; the diff between sessions then cleanly attributes behaviour change to stored feedback.

**Metrics per session:** avg response words, clarifying questions, examples/response, difficulty level, tone, % thumbs-up, # rules applied, quiz-first.

**Failure handling:** every LLM call goes through `safe_generate` (3 tries, 0.4s·2ⁿ backoff, fallback text, `meta.fallback=true`). State is persisted before/after each step.
