# 🧭 PrepPilot — a sidekick that learns how *you* learn
vlinder AI Agent Hackathon · **Track 2: Sidekick** · interview-prep domain (swap the domain in `app/agent/clarifier.py` + `mock.py` KB).

| Track requirement | Where it lives |
|---|---|
| **Ask before assuming** | `app/agent/clarifier.py` – asks only about *missing* slots (role, timeline, level, weak areas, hours/day). Unanswered or invalid details keep the session in clarification; remembered facts mean later sessions ask **0** questions. |
| **Guide step by step** | `planner.py` + `stage_runner.py` – Diagnose → Plan → Learn → Practice → Review. A stage must be delivered before it can be completed, and chat/quizzes stay within the active stage. |
| **Learn from feedback** | `app/feedback/collector.py` (👍/👎 + tags + free text) → `app/memory/rule_engine.py` (rules with confidence, evidence, decay, conflict handling) → injected into the system prompt (`prompts.py`). |
| **Session 5 ≠ Session 1** | `app/explain/session_diff.py` (metrics), `why.py` ("why did you do that?" citing rules + feedback ids), Learning Profile + Session Diff tabs in the UI, and `simulate/simulate_sessions.py` which produces proof in `/evidence`; an end-to-end test checks that session five changed and cites session-one feedback. |

## Quick start (VS Code)
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # default LLM_PROVIDER=mock works offline
pytest
python simulate/simulate_sessions.py                   # writes evidence/ (transcripts, metrics, chart)
streamlit run ui/app.py                                # the app
uvicorn app.main:app --reload                          # optional REST API (docs at /docs)
```
### Use a real model
Set in `.env`: `LLM_PROVIDER=claude|gemini|openai|ollama`, the matching API key, optionally `LLM_MODEL`.
All providers sit behind one interface: `generate(messages, system)` (`app/llm/`).
The **MockLLM** reads the `PREFERENCE RULES:` block of the prompt and changes its output (length, examples, difficulty, tone, quiz position) – that's how tests/simulation prove the loop without API cost. With a real model the same rules are followed as natural-language instructions.

## What is "real" vs offline
With a real provider (`LLM_PROVIDER=claude|gemini|openai|ollama`) the model does all of this:
* **Intake for any goal** (IELTS, guitar, SQL, interviews…): extracts what you stated, asks only about what's missing, in questions it writes itself.
* **Topics & plan** generated for your goal, weak areas first, re-ordered by quiz mastery.
* **Stage content + follow-up chat** (ask questions inside any stage), shaped by your learned preference rules.
* **Quizzes**: generated, answered by you in the UI, **graded by the model** with feedback; mastery updates.
* **Free-text feedback** ("it drones on") is distilled by the model into validated rules.
Every model call has a deterministic fallback (regex intake, built-in topics, keyword grading) so a bad/failed response never breaks a session. The default `mock` provider is only an offline/test model with sample interview content.

## Accounts and deployment
The Streamlit app now requires an account. Create one with an email and a password of at
least 8 characters, then sign in to access your learning sessions. Passwords are stored
as salted PBKDF2 hashes in SQLite; account and learning data share the configured database.

To deploy on Render, connect this repository and use the included `render.yaml` blueprint.
It builds the Docker image and mounts a persistent disk at `/var/data` so account and
session data survive redeployments. The blueprint starts with the offline `mock` LLM;
configure `LLM_PROVIDER` and the matching provider API key as Render environment variables
to enable a real model. Do not commit `.env` or provider keys. Hosted deployment requires
a Render account and a repository connected to Render.

## How learning works
1. Each response stores which rule ids were applied (`messages.rules_applied`).
2. User gives 👍/👎, tags (`too_long`, `need_examples`, `too_basic`, `too_formal`, …) and/or free text ("make it shorter").
3. At **finish session**, `rule_engine.consolidate` converts feedback → rules `dimension:value` (e.g. `length:short`).
   * same signal again → confidence ↑ · contradicting signal → confidence ↓ (rule flips if the user keeps disagreeing)
   * confidence decays ~3 %/day since last reinforcement; rules < 0.2 are dropped
   * only the best rule per dimension (≥ 0.4) and max 6 overall reach the prompt
4. Quiz results update topic mastery (weak/ok/strong) which re-orders the plan.

## Safety & privacy (`app/safety/guardrails.py`)
* Input sanitising: control chars stripped, max length, prompt-injection phrases neutralised and flagged; user text is wrapped as `<user_content>` data in prompts.
* PII (emails, phone numbers) redacted **before** anything is stored.
* LLM failures: retry with exponential backoff → safe fallback message; the stage is still recorded, progress never lost.
* Privacy tab: view all stored data, **Forget me** deletes everything for the user.
* Synthetic persona only; no real personal data.

## Evidence (`/evidence`, regenerate with the simulator)
`session_diff.md`/`.png` (session 1 vs 5), `metrics.json`, `transcripts.md`, `profile_after_5_sessions.json`, `why_example.json`.

## Credits
FastAPI, Uvicorn, Streamlit, httpx, python-dotenv, matplotlib, pytest (all open source). SQLite via Python's stdlib `sqlite3`. All application code written during the hackathon.
