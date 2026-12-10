"""Streamlit UI.  Run: streamlit run ui/app.py"""
import json
import sqlite3
import sys
import uuid
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import config  # noqa: E402
from app import auth  # noqa: E402
from app.agent.clarifier import QUESTIONS  # noqa: E402
from app.agent.orchestrator import Sidekick  # noqa: E402
from app.explain import session_diff, why  # noqa: E402
from app.feedback.collector import AVAILABLE_TAGS  # noqa: E402
from app.llm import get_llm  # noqa: E402
from app.memory import profile  # noqa: E402
from app.memory.store import Store  # noqa: E402

st.set_page_config(page_title="PrepPilot", page_icon="🧭", layout="wide")

st.html("""
<style>
:root {
  --pp-bg: #08111f;
  --pp-surface: #111d2d;
  --pp-surface-raised: #17263a;
  --pp-border: #293a51;
  --pp-text: #f2f6fc;
  --pp-muted: #b5c3d6;
  --pp-mint: #68e0c3;
  --pp-blue: #79aaff;
  --pp-violet: #b6a2ff;
}

[data-testid="stAppViewContainer"] {
  color: var(--pp-text);
  background:
    radial-gradient(ellipse at 18% 45%, rgba(39, 101, 121, .18), transparent 35%),
    radial-gradient(ellipse at 82% 12%, rgba(67, 91, 166, .2), transparent 34%),
    #08111f;
  overflow-x: hidden;
}
[data-testid="stHeader"] { background: rgba(8, 17, 31, .82); }
[data-testid="stMainBlockContainer"] {
  box-sizing: border-box;
  width: 100%;
  max-width: 1180px;
  padding: 5rem 2rem 3rem !important;
}
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0d1929 0%, #0b1422 100%);
  border-right: 1px solid var(--pp-border);
}
[data-testid="stSidebar"] h1 { margin-bottom: .4rem; color: #f3f7ff; letter-spacing: -.04em; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: var(--pp-muted); }
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top: 0 !important; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 1rem !important; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .75rem; }

h1, h2, h3 { color: #f3f7ff; letter-spacing: -.035em; }
h1 { font-size: clamp(1.8rem, 3vw, 2.45rem); }
p, label, [data-testid="stCaptionContainer"] { color: var(--pp-muted); }

.pp-hero {
  position: relative;
  display: flex;
  min-height: 155px;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  overflow: hidden;
  margin: 0 0 1.6rem;
  padding: 26px 30px;
  border: 1px solid rgba(146, 183, 230, .2);
  border-radius: 22px;
  background:
    radial-gradient(circle at 88% 18%, rgba(131, 183, 255, .18), transparent 25%),
    linear-gradient(115deg, rgba(28, 54, 69, .93), rgba(31, 39, 72, .94) 56%, rgba(48, 39, 77, .92));
  box-shadow: 0 18px 55px rgba(0, 0, 0, .22);
  animation: pp-enter .65s cubic-bezier(.2, .75, .25, 1) both;
}
.pp-hero::after {
  position: absolute;
  top: -105px;
  right: 12%;
  width: 250px;
  height: 250px;
  border: 1px solid rgba(194, 221, 255, .13);
  border-radius: 50%;
  box-shadow: 0 0 0 25px rgba(194, 221, 255, .025), 0 0 0 55px rgba(194, 221, 255, .02);
  content: "";
  pointer-events: none;
}
.pp-hero-copy { position: relative; z-index: 1; }
.pp-hero-kicker {
  margin: 0 0 8px;
  color: #a8e7cb;
  font-size: .68rem;
  font-weight: 700;
  letter-spacing: .16em;
}
.pp-hero h1 { margin: 0 0 7px; color: #f4f7ff; font-size: clamp(1.45rem, 2.5vw, 2rem); }
.pp-hero h1 span { color: #9be4c2; }
.pp-hero-copy > p:last-child { margin: 0; color: #c0cde0; font-size: .9rem; }
.pp-hero-pill {
  position: relative;
  z-index: 1;
  flex: 0 0 auto;
  padding: 9px 13px;
  border: 1px solid rgba(190, 224, 255, .22);
  border-radius: 999px;
  background: rgba(9, 17, 30, .28);
  color: #d7e8ff;
  font-size: .72rem;
  letter-spacing: .04em;
  backdrop-filter: blur(8px);
}

.stTabs [role="tablist"] {
  display: flex;
  align-items: center;
  gap: 8px;
  border-bottom: 1px solid var(--pp-border);
}
.stTabs [role="tab"] {
  min-height: 44px;
  padding: 0 15px;
  border-radius: 10px 10px 0 0;
  color: var(--pp-muted);
  transition: color .2s ease, background .2s ease;
}
.stTabs [role="tab"]:hover { background: rgba(121, 170, 255, .08); color: var(--pp-text); }
.stTabs [role="tab"][aria-selected="true"] {
  color: var(--pp-mint) !important;
  background: rgba(104, 224, 195, .09);
}
.react-aria-SelectionIndicator {
  background: linear-gradient(90deg, var(--pp-mint), var(--pp-blue)) !important;
}

[data-testid="stChatMessage"] {
  margin: .85rem 0;
  padding: 1rem 1.1rem;
  border: 1px solid var(--pp-border);
  border-radius: 17px;
  background: linear-gradient(145deg, #142238, #101b2b);
  box-shadow: 0 8px 24px rgba(0, 0, 0, .12);
  animation: pp-enter .42s ease-out both;
  transition: border-color .2s ease, transform .2s ease, box-shadow .2s ease;
}
[data-testid="stChatMessage"]:hover {
  transform: translateY(-2px);
  border-color: rgba(104, 224, 195, .32);
  box-shadow: 0 12px 30px rgba(0, 0, 0, .2);
}
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] { color: #e2eaf5; }

[data-testid="stExpander"], [data-testid="stForm"], [data-testid="stMetric"] {
  border: 1px solid var(--pp-border) !important;
  border-radius: 14px !important;
  background: var(--pp-surface) !important;
  transition: border-color .2s ease, box-shadow .2s ease, transform .2s ease;
}
[data-testid="stExpander"]:hover, [data-testid="stMetric"]:hover {
  border-color: rgba(121, 170, 255, .34) !important;
  box-shadow: 0 9px 24px rgba(0, 0, 0, .16);
}
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  box-sizing: border-box;
  width: 100%;
  border: 1px solid #344760 !important;
  border-radius: 11px !important;
  background: #0b1727 !important;
  box-shadow: none !important;
  transition: border-color .2s ease, box-shadow .2s ease;
}
[data-testid="stTextInputRootElement"] {
  display: flex;
  align-items: center;
}
[data-testid="stTextInputField"], [data-testid="stTextArea"] textarea {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  border: 0 !important;
  background: transparent !important;
  color: var(--pp-text) !important;
  box-shadow: none !important;
}
[data-testid="stTextInputField"] { flex: 1 1 auto; }
[data-testid="stTextInputRootElement"]:focus-within,
[data-testid="stTextAreaRootElement"]:focus-within {
  border-color: var(--pp-mint) !important;
  box-shadow: 0 0 0 3px rgba(104, 224, 195, .12) !important;
}
[data-testid="stTextInputRootElement"] button[aria-label="Show password"],
[data-testid="stTextInputRootElement"] button[aria-label="Hide password"] {
  display: grid;
  width: 32px;
  height: 32px;
  flex: 0 0 32px;
  place-items: center;
  align-self: center;
  margin: 0 4px 0 0;
}
[data-testid="stTextInputField"]::placeholder, [data-testid="stTextArea"] textarea::placeholder {
  color: #7f91a9 !important;
}
button[kind^="primary"], [data-testid^="stBaseButton-primary"] {
  box-sizing: border-box;
  border: 1px solid var(--pp-mint) !important;
  border-radius: 11px !important;
  background: linear-gradient(105deg, #168e83, #2467d6) !important;
  color: #fff !important;
  font-weight: 700 !important;
  transition: transform .18s ease, box-shadow .18s ease, filter .18s ease;
}
button[kind^="primary"]:hover, [data-testid^="stBaseButton-primary"]:hover {
  transform: translateY(-2px);
  border-color: #8af0d5 !important;
  box-shadow: 0 10px 24px rgba(36, 103, 214, .32);
  filter: brightness(1.06);
}
[data-testid="stBaseButton-secondary"] {
  border-radius: 10px !important;
  transition: transform .18s ease, border-color .18s ease;
}
[data-testid="stBaseButton-secondary"]:hover { transform: translateY(-1px); border-color: var(--pp-blue) !important; }
[data-testid="stProgressBar"] > div > div { background: linear-gradient(90deg, var(--pp-mint), var(--pp-blue)); }
[data-testid="stAlert"] { border-radius: 12px; }

@keyframes pp-enter {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
@media (max-width: 760px) {
  .pp-hero { align-items: flex-start; flex-direction: column; padding: 22px; }
  .pp-hero-pill { font-size: .65rem; }
  [data-testid="stMainBlockContainer"] { padding: 4.5rem 1rem 2rem !important; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; animation-duration: .01ms !important; transition-duration: .01ms !important; }
}
.pp-auth-marker { display: none; }
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stMainBlockContainer"] {
  display: flex;
  min-height: calc(100vh - 2rem);
  min-height: calc(100dvh - 2rem);
  align-items: center;
  justify-content: center;
  padding-top: 5rem !important;
  padding-bottom: 2rem !important;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stMainBlockContainer"] > div {
  width: 100%;
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) {
  --pp-auth-card-min-height: 480px;
  align-items: stretch;
  gap: clamp(1.25rem, 3vw, 2.5rem);
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"] {
  box-sizing: border-box;
  min-width: 0;
  min-height: var(--pp-auth-card-min-height);
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:first-child {
  display: flex;
  align-items: center;
  padding: 2.25rem;
  border: 1px solid rgba(104, 224, 195, .2);
  border-radius: 22px;
  background:
    radial-gradient(ellipse at 88% 8%, rgba(104, 224, 195, .15), transparent 42%),
    linear-gradient(145deg, rgba(20, 43, 61, .94), rgba(15, 26, 43, .95));
  box-shadow: 0 22px 60px rgba(0, 0, 0, .22);
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:first-child h2 {
  margin: 0 0 1.5rem;
  color: #f6f9ff;
  font-size: clamp(2rem, 3.5vw, 3rem);
  line-height: 1.08;
  letter-spacing: -.055em;
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:first-child h3 {
  max-width: 500px;
  margin: 0 0 1rem;
  color: #e9f4f4;
  font-size: clamp(1.45rem, 2.2vw, 2rem);
  line-height: 1.25;
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:first-child p {
  max-width: 460px;
  margin: 0 0 .75rem;
  line-height: 1.65;
  overflow-wrap: anywhere;
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:last-child {
  display: flex;
  align-items: center;
  padding: 2.25rem;
  border: 1px solid rgba(121, 170, 255, .22);
  border-radius: 22px;
  background: linear-gradient(155deg, rgba(17, 29, 48, .98), rgba(11, 21, 36, .98));
  box-shadow: 0 22px 60px rgba(0, 0, 0, .22);
}
[data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:last-child > [data-testid="stVerticalBlock"] {
  width: 100%;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) .stTabs,
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [role="tabpanel"],
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stForm"],
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stTextInput"] {
  width: 100%;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stForm"] {
  padding: 0 !important;
  border: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stForm"] > [data-testid="stVerticalBlock"] {
  gap: 1rem;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stWidgetLabel"] {
  margin-bottom: .35rem;
}
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) button[kind^="primary"],
[data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid^="stBaseButton-primary"] {
  width: 100%;
  min-height: 44px;
}
@media (min-width: 761px) and (max-width: 1050px) {
  [data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stMainBlockContainer"] {
    padding-right: 1.5rem !important;
    padding-left: 1.5rem !important;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) {
    --pp-auth-card-min-height: 430px;
    gap: 1.25rem;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"] {
    padding: 1.5rem;
  }
}
@media (max-width: 760px) {
  [data-testid="stAppViewContainer"]:has(.pp-auth-marker) [data-testid="stMainBlockContainer"] {
    min-height: auto;
    padding: 4.5rem 1rem 1rem !important;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) {
    --pp-auth-card-min-height: 0px;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-auto-rows: 1fr;
    align-items: stretch;
    gap: 1.25rem;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"] {
    width: 100%;
    min-width: 0;
    height: 100%;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:first-child {
    padding: 1.5rem;
  }
  [data-testid="stHorizontalBlock"]:has(.pp-auth-marker) > [data-testid="stColumn"]:last-child {
    padding: 1.25rem;
  }
}
</style>
""")


@st.cache_resource
def get_store():
    return Store(config.db_path())


auth_store = get_store()
current_user = st.session_state.get("authenticated_user")
if not current_user:
    auth_intro, auth_panel = st.columns([1, 1], gap="large")
    with auth_intro:
        st.html('<span class="pp-auth-marker" aria-hidden="true"></span>')
        st.markdown("## 🧭 PrepPilot")
        st.markdown("### Learn with focus. Grow with confidence.")
        st.write(
            "A personal learning space with a clear plan, hands-on practice, "
            "and thoughtful guidance that adapts to you."
        )
        st.caption("SIGN IN TO CONTINUE  ·  NEW HERE? CREATE AN ACCOUNT")

    with auth_panel:
        sign_in_tab, sign_up_tab = st.tabs(["Sign in", "Create account"])

        with sign_in_tab:
            with st.form("sign_in_form"):
                email = st.text_input("Email", autocomplete="email")
                password = st.text_input("Password", type="password", autocomplete="current-password")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted:
                account = auth_store.get_account_by_email(auth.normalize_email(email))
                if account and auth.verify_password(password, account["password_hash"] or ""):
                    st.session_state["authenticated_user"] = {
                        "id": account["id"],
                        "name": account["display_name"] or account["email"],
                    }
                    st.rerun()
                st.error("Email or password is incorrect.")

        with sign_up_tab:
            with st.form("sign_up_form"):
                name = st.text_input("Name", autocomplete="name")
                email = st.text_input("Email address", autocomplete="email", key="signup_email")
                password = st.text_input("Password (at least 8 characters)", type="password",
                                         autocomplete="new-password")
                confirm_password = st.text_input("Confirm password", type="password",
                                                 autocomplete="new-password")
                submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if submitted:
                normalized_email = auth.normalize_email(email)
                if not name.strip():
                    st.error("Enter your name.")
                elif not auth.valid_email(normalized_email):
                    st.error("Enter a valid email address.")
                elif len(password) < 8:
                    st.error("Use a password with at least 8 characters.")
                elif password != confirm_password:
                    st.error("The passwords do not match.")
                else:
                    user_id = str(uuid.uuid4())
                    try:
                        auth_store.create_account(
                            user_id,
                            normalized_email,
                            auth.hash_password(password),
                            name.strip(),
                        )
                    except sqlite3.IntegrityError:
                        st.error("An account with that email already exists. Sign in instead.")
                    else:
                        st.session_state["authenticated_user"] = {
                            "id": user_id,
                            "name": name.strip(),
                        }
                        st.rerun()
    st.stop()


@st.cache_resource
def get_sidekick():
    return Sidekick(auth_store, get_llm())


sk = get_sidekick()
store = sk.store
st.sidebar.title("🧭 PrepPilot")
st.sidebar.caption("YOUR PERSONAL LEARNING SIDEKICK")
user = current_user["id"]
st.sidebar.caption(f"Signed in as **{current_user['name']}**")
st.sidebar.caption(f"Model: {sk.llm.name}")
if sk.llm.name == "mock":
    st.warning("Running on the offline MOCK model (built-in sample content). Set LLM_PROVIDER and an API key in .env "
               "for real AI answers, quizzes and grading.", icon="⚠️")
sessions = store.user_sessions(user)
labels = {s["id"]: f"Session #{s['id']} ({s['phase']})" for s in sessions}
sid = st.session_state.get("sid")
if sessions:
    ids = [s["id"] for s in sessions]
    sid = st.sidebar.selectbox("Session", ids, index=ids.index(sid) if sid in ids else len(ids) - 1,
                               format_func=labels.get)
    st.session_state["sid"] = sid
sess = store.get_session(sid) if sid else None
if sess and sess["user_id"] != user:
    sess = None

if sess and sess["plan"]:
    st.sidebar.subheader("Stage tracker")
    for i, s in enumerate(sess["plan"]):
        icon = {"done": "✅", "delivered": "🟡", "pending": "⚪"}[s["status"]]
        st.sidebar.write(f"{icon} {i+1}. {s['name']}" + (" ← current" if i == sess["current_stage"] else ""))

if st.sidebar.button("Sign out", use_container_width=True):
    st.session_state.pop("authenticated_user", None)
    st.session_state.pop("sid", None)
    st.rerun()

st.html("""
<section class="pp-hero">
  <div class="pp-hero-copy">
    <p class="pp-hero-kicker">YOUR PERSONAL LEARNING WORKSPACE</p>
    <h1>Make progress that <span>feels personal.</span></h1>
    <p>A focused plan, practical learning, and a sidekick that adapts as you go.</p>
  </div>
  <div class="pp-hero-pill">PREPPILOT &nbsp;·&nbsp; LEARN WITH INTENTION</div>
</section>
""")

if sess:
    plan = sess["plan"] or []
    completed_stages = sum(stage["status"] == "done" for stage in plan)
    current_stage = (
        plan[sess["current_stage"]]["name"]
        if plan and 0 <= sess["current_stage"] < len(plan)
        else "Session complete"
    )
    with st.container(border=True):
        overview_goal, overview_focus, overview_progress, overview_status = st.columns([2.4, 1.5, 1.2, 1])
        overview_goal.caption("LEARNING GOAL")
        overview_goal.write(sess["goal"])
        overview_focus.metric("Current focus", current_stage)
        overview_progress.metric("Stages complete", f"{completed_stages} / {len(plan)}")
        overview_status.metric("Session", sess["phase"].replace("_", " ").title())
        if plan:
            st.progress(completed_stages / len(plan))

tab_chat, tab_profile, tab_diff, tab_privacy = st.tabs(["💬 Sidekick", "🧠 Learning Profile", "📊 Session Diff", "🔒 Privacy"])

with tab_chat:
    if not sess:
        goal = st.text_area("What do you want help with?", "Help me prepare for interviews")
        if st.button("Start session", type="primary"):
            st.session_state["sid"] = sk.start(user, goal)["session_id"]
            st.rerun()
    else:
        feedback_by_message = {
            f["message_id"] for f in store.get_feedback(uid=user, sid=sess["id"])
            if f["message_id"] is not None
        }
        for m in store.get_messages(sess["id"]):
            with st.chat_message("user" if m["role"] == "user" else "assistant"):
                st.markdown(m["content"])
                if m["kind"] in ("stage", "chat", "quiz") and m["role"] == "assistant":
                    st.caption(f"Stage: {m['meta']['stage']} · rules applied: {m['meta']['rule_keys'] or 'none (defaults)'}")
                    with st.expander("Why did you answer like this?"):
                        st.write(why.explain_message(store, m["id"])["summary"])
                    if m["id"] in feedback_by_message:
                        st.caption("Feedback saved. I'll use it to shape a future session.")
                    else:
                        with st.expander("Give feedback"):
                            with st.form(f"fb{m['id']}"):
                                thumb = st.radio("Overall", [1, -1], format_func=lambda x: "👍" if x > 0 else "👎",
                                                 horizontal=True)
                                tags = st.multiselect("What was it like?", AVAILABLE_TAGS)
                                text = st.text_input("Anything else? (optional)")
                                if st.form_submit_button("Send feedback"):
                                    sk.submit_feedback(user, sess["id"], m["id"], thumb, tags, text)
                                    st.rerun()
        if sess["phase"] == "clarify":
            st.info("I need a bit more detail before planning.")
            with st.form("clarify"):
                answers = {}
                for slot in [s for s in QUESTIONS if not store.get_facts(user).get(s)]:
                    answers[slot] = st.text_input(QUESTIONS[slot], key=f"q_{slot}")
                if st.form_submit_button("Submit answers"):
                    sk.answer_clarifications(sess["id"], answers)
                    st.rerun()
        elif sess["phase"] == "guided":
            stage = sess["plan"][sess["current_stage"]]
            if stage["status"] == "pending":
                if st.button(f"▶ Start stage: {stage['name']}", type="primary"):
                    sk.deliver_stage(sess["id"])
                    st.rerun()
            else:
                msgs = store.get_messages(sess["id"])
                graded = {m["meta"].get("quiz_id") for m in msgs if m["kind"] == "quiz_result"}
                open_quiz = next((m for m in reversed(msgs) if m["kind"] == "quiz" and m["role"] == "assistant"
                                  and m["id"] not in graded), None)
                if open_quiz:
                    with st.form(f"quizform{open_quiz['id']}"):
                        st.write("**Your answers**")
                        ans = [st.text_area(f"{i+1}. {q['q']}", key=f"a{open_quiz['id']}_{i}")
                               for i, q in enumerate(open_quiz["meta"]["questions"])]
                        if st.form_submit_button("Submit for grading"):
                            res = sk.grade_quiz(sess["id"], open_quiz["id"], ans)
                            st.success(f"Score {res['score']:.0%}. Topic mastery updated.")
                            st.rerun()
                c1, c2 = st.columns(2)
                if stage["name"] in ("Learn", "Practice", "Review") and not open_quiz and c1.button("📝 Quiz me on this topic"):
                    sk.generate_quiz(sess["id"])
                    st.rerun()
                if c2.button("✔ Mark stage complete", type="primary"):
                    sk.complete_stage(sess["id"])
                    st.rerun()
                with st.form(f"stage_reply_{sess['id']}_{sess['current_stage']}", clear_on_submit=True):
                    response = st.text_area(
                        "Your answer or follow-up",
                        placeholder="Type your attempt or question here…",
                        height=100,
                    )
                    submitted = st.form_submit_button("Send to Sidekick", type="primary")
                if submitted:
                    if response.strip():
                        sk.chat(sess["id"], response)
                        st.rerun()
                    else:
                        st.warning("Write an answer or question before sending.")
        elif sess["phase"] == "feedback":
            st.success("All stages done! Finish the session so I can learn from your feedback.")
            if st.button("Finish session & learn", type="primary"):
                res = sk.finish(sess["id"])
                st.json(res["rule_changes"])
                st.rerun()
        else:
            st.success("Session finished.")
        if st.button("➕ New session"):
            st.session_state.pop("sid", None)
            st.rerun()

with tab_profile:
    p = profile.build_profile(store, user)
    st.subheader("What I've learned about you")
    st.write(f"Sessions so far: **{p['sessions']}**")
    if p["rules"]:
        for r in p["rules"]:
            st.markdown(f"**{r['summary']}**  \n`{r['key']}` · confidence {r['confidence']:.2f} · "
                        f"based on {r['evidence_count']} feedback item(s)")
            st.progress(min(r["confidence"], 1.0))
    else:
        st.caption("Nothing learned yet. Give feedback and finish a session.")
    c1, c2 = st.columns(2)
    c1.subheader("Remembered facts")
    c1.json(p["facts"])
    c2.subheader("Topic mastery")
    c2.json(p["mastery"])

with tab_diff:
    ss = store.user_sessions(user)
    if len(ss) < 2:
        st.caption("Complete at least two sessions to compare them.")
    else:
        ids = [s["id"] for s in ss]
        a = st.selectbox("Session A", ids, index=0)
        b = st.selectbox("Session B", ids, index=len(ids) - 1)
        rows = session_diff.compare(store, a, b)
        st.table(rows)
        num = [r for r in rows if isinstance(r["session_a"], (int, float)) and not isinstance(r["session_a"], bool)
               and r["metric"] in ("avg_response_words", "clarifying_questions", "avg_examples_per_response", "difficulty_level")]
        for r in num:
            st.write(r["metric"])
            st.bar_chart({"Session A": [r["session_a"]], "Session B": [r["session_b"]]})

with tab_privacy:
    st.write("You own your memory. Everything stored about you is below; emails/phones are redacted before storage.")
    with st.expander("View my stored data"):
        st.code(json.dumps(store.export_user(user), indent=2, default=str)[:20000])
    if st.button("🗑 Forget me (delete everything)"):
        store.forget_user(user)
        st.session_state.pop("authenticated_user", None)
        st.session_state.pop("sid", None)
        st.rerun()
