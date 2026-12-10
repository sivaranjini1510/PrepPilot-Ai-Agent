"""SQLite persistence: users, sessions, messages, feedback, rules, facts, mastery."""
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, created TEXT, email TEXT UNIQUE, password_hash TEXT, display_name TEXT
);
CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, goal TEXT,
  phase TEXT, plan TEXT, current_stage INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, user_id TEXT,
  role TEXT, kind TEXT, content TEXT, rules_applied TEXT, meta TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, session_id INTEGER,
  message_id INTEGER, thumb INTEGER, tags TEXT, text TEXT, processed INTEGER DEFAULT 0, created TEXT);
CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, dim TEXT, value TEXT,
  text TEXT, confidence REAL, evidence TEXT, created TEXT, last_reinforced TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS facts(user_id TEXT, key TEXT, value TEXT, updated TEXT, PRIMARY KEY(user_id, key));
CREATE TABLE IF NOT EXISTS mastery(user_id TEXT, topic TEXT, level TEXT, score REAL, updated TEXT,
  PRIMARY KEY(user_id, topic));
"""
JSON_COLS = ("plan", "rules_applied", "meta", "tags", "evidence")


class Store:
    def __init__(self, path=":memory:", clock=None):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        user_columns = {row["name"] for row in self.conn.execute("PRAGMA table_info(users)")}
        for column, definition in (
            ("email", "TEXT"),
            ("password_hash", "TEXT"),
            ("display_name", "TEXT"),
        ):
            if column not in user_columns:
                self.conn.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        self.conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")
        self.conn.commit()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.lock = threading.RLock()

    # -- helpers
    def now(self):
        return self.clock().isoformat()

    def _x(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur

    def _q(self, sql, args=()):
        with self.lock:
            rows = [dict(r) for r in self.conn.execute(sql, args).fetchall()]
        for r in rows:
            for c in JSON_COLS:
                if c in r and isinstance(r[c], str):
                    try:
                        r[c] = json.loads(r[c])
                    except ValueError:
                        pass
        return rows

    # -- users / sessions
    def ensure_user(self, uid):
        self._x("INSERT OR IGNORE INTO users(id,created) VALUES(?,?)", (uid, self.now()))

    def create_account(self, uid, email, password_hash, display_name):
        self._x(
            "INSERT INTO users(id,created,email,password_hash,display_name) VALUES(?,?,?,?,?)",
            (uid, self.now(), email, password_hash, display_name),
        )

    def get_account_by_email(self, email):
        rows = self._q("SELECT * FROM users WHERE email=?", (email,))
        return rows[0] if rows else None

    def new_session(self, uid, goal):
        return self._x("INSERT INTO sessions(user_id,goal,phase,plan,created) VALUES(?,?,?,?,?)",
                       (uid, goal, "new", "[]", self.now())).lastrowid

    def get_session(self, sid):
        r = self._q("SELECT * FROM sessions WHERE id=?", (sid,))
        return r[0] if r else None

    def update_session(self, sid, **kw):
        for k, v in kw.items():
            self._x(f"UPDATE sessions SET {k}=? WHERE id=?", (json.dumps(v) if k == "plan" else v, sid))

    def user_sessions(self, uid):
        return self._q("SELECT * FROM sessions WHERE user_id=? ORDER BY id", (uid,))

    # -- messages
    def add_message(self, sid, uid, role, kind, content, rules_applied=None, meta=None):
        return self._x("INSERT INTO messages(session_id,user_id,role,kind,content,rules_applied,meta,created) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (sid, uid, role, kind, content, json.dumps(rules_applied or []),
                        json.dumps(meta or {}), self.now())).lastrowid

    def get_messages(self, sid, kind=None):
        q, a = "SELECT * FROM messages WHERE session_id=?", [sid]
        if kind:
            q, a = q + " AND kind=?", a + [kind]
        return self._q(q + " ORDER BY id", a)

    def get_message(self, mid):
        r = self._q("SELECT * FROM messages WHERE id=?", (mid,))
        return r[0] if r else None

    # -- feedback
    def add_feedback(self, uid, sid, mid, thumb, tags, text):
        return self._x("INSERT INTO feedback(user_id,session_id,message_id,thumb,tags,text,created) VALUES(?,?,?,?,?,?,?)",
                       (uid, sid, mid, thumb, json.dumps(tags or []), text or "", self.now())).lastrowid

    def get_feedback(self, uid=None, sid=None, fid=None, unprocessed=False):
        q, a = "SELECT * FROM feedback WHERE 1=1", []
        for col, v in (("user_id", uid), ("session_id", sid), ("id", fid)):
            if v is not None:
                q, a = q + f" AND {col}=?", a + [v]
        if unprocessed:
            q += " AND processed=0"
        return self._q(q + " ORDER BY id", a)

    def mark_feedback_processed(self, ids):
        for i in ids:
            self._x("UPDATE feedback SET processed=1 WHERE id=?", (i,))

    # -- rules
    def get_rules(self, uid, active_only=True):
        q = "SELECT * FROM rules WHERE user_id=?" + (" AND active=1" if active_only else "")
        return self._q(q + " ORDER BY id", (uid,))

    def add_rule(self, uid, dim, value, text, conf, evidence):
        now = self.now()
        return self._x("INSERT INTO rules(user_id,dim,value,text,confidence,evidence,created,last_reinforced) "
                       "VALUES(?,?,?,?,?,?,?,?)", (uid, dim, value, text, conf, json.dumps(evidence), now, now)).lastrowid

    def update_rule(self, rid, **kw):
        for k, v in kw.items():
            self._x(f"UPDATE rules SET {k}=? WHERE id=?", (json.dumps(v) if k == "evidence" else v, rid))

    def get_rule(self, rid):
        r = self._q("SELECT * FROM rules WHERE id=?", (rid,))
        return r[0] if r else None

    # -- facts & mastery
    def upsert_fact(self, uid, key, value):
        self._x("INSERT OR REPLACE INTO facts VALUES(?,?,?,?)", (uid, key, value, self.now()))

    def get_facts(self, uid):
        return {r["key"]: r["value"] for r in self._q("SELECT * FROM facts WHERE user_id=?", (uid,))}

    def upsert_mastery(self, uid, topic, level, score):
        self._x("INSERT OR REPLACE INTO mastery VALUES(?,?,?,?,?)", (uid, topic, level, score, self.now()))

    def get_mastery(self, uid):
        return {r["topic"]: r for r in self._q("SELECT * FROM mastery WHERE user_id=?", (uid,))}

    # -- privacy
    def export_user(self, uid):
        out = {"user": uid}
        for t in ("sessions", "messages", "feedback", "rules", "facts", "mastery"):
            out[t] = self._q(f"SELECT * FROM {t} WHERE user_id=?", (uid,))
        return out

    def forget_user(self, uid):
        for t in ("messages", "feedback", "rules", "facts", "mastery", "sessions"):
            self._x(f"DELETE FROM {t} WHERE user_id=?", (uid,))
        self._x("DELETE FROM users WHERE id=?", (uid,))
