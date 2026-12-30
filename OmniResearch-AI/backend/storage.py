"""SQLite: persistent documents, chats and research jobs."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4
import config

DATA = config.DATA
AGENTS = config.AGENTS


class SessionStoreUnavailable(RuntimeError):
    pass


_SESSION_SCHEMA_READY = False

def now():
    return datetime.now(timezone.utc).isoformat()

@contextmanager
def connection():
    db = sqlite3.connect(DATA / "omni.sqlite3", timeout=20)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()

@contextmanager
def session_connection():
    global _SESSION_SCHEMA_READY
    if not config.SESSION_DATABASE_URL:
        with connection() as db:
            yield db
        return

    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise SessionStoreUnavailable("PostgreSQL session support is unavailable.") from exc

    try:
        with psycopg.connect(
            config.SESSION_DATABASE_URL,
            connect_timeout=10,
            row_factory=dict_row,
        ) as db:
            if not _SESSION_SCHEMA_READY:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS omni_sessions (
                        token_hash TEXT PRIMARY KEY,
                        username TEXT NOT NULL,
                        expires_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL
                    )
                """)
            yield db
    except psycopg.Error as exc:
        raise SessionStoreUnavailable("The external session database is unavailable.") from exc
    else:
        _SESSION_SCHEMA_READY = True

def init_db():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, pages INTEGER,
            chunks INTEGER, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
            content TEXT NOT NULL, sources TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, topic TEXT NOT NULL, mode TEXT NOT NULL,
            source_mode TEXT NOT NULL, status TEXT NOT NULL,
            activity TEXT NOT NULL, result TEXT, error TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, username TEXT NOT NULL,
            expires_at TEXT NOT NULL, created_at TEXT NOT NULL
        );
        """)
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now(),))
        # A local server restart cannot resume an in-flight job.
        db.execute("UPDATE jobs SET status='failed', error='Server restarted. Please run again.' WHERE status IN ('queued','running')")

def documents():
    with connection() as db:
        return [dict(x) for x in db.execute("SELECT * FROM documents ORDER BY created_at DESC")]

def add_document(doc_id, name, pages, chunks):
    record = dict(id=doc_id, name=name, pages=pages, chunks=chunks, created_at=now())
    with connection() as db:
        db.execute("INSERT INTO documents VALUES (:id,:name,:pages,:chunks,:created_at)", record)
    return record

def remove_document(doc_id):
    with connection() as db:
        db.execute("DELETE FROM documents WHERE id=?", (doc_id,))

def messages():
    with connection() as db:
        rows = [dict(x) for x in db.execute("SELECT * FROM messages ORDER BY id")]
    for row in rows:
        row["sources"] = json.loads(row["sources"])
    return rows

def save_chat(question, answer, sources):
    with connection() as db:
        db.executemany("INSERT INTO messages(role,content,sources,created_at) VALUES(?,?,?,?)", [
            ("user", question, "[]", now()), ("assistant", answer, json.dumps(sources, ensure_ascii=False), now())
        ])

def clear_chat():
    with connection() as db:
        db.execute("DELETE FROM messages")

def new_job(topic, mode, source_mode):
    job_id = str(uuid4())
    activity = [{"agent": agent, "status": "pending", "detail": "Waiting"} for agent in AGENTS]
    with connection() as db:
        db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?)",
                   (job_id, topic, mode, source_mode, "queued", json.dumps(activity), None, None, now()))
    return get_job(job_id)

def decode_job(row):
    if row is None:
        return None
    record = dict(row)
    record["activity"] = json.loads(record["activity"])
    record["result"] = json.loads(record["result"]) if record["result"] else None
    return record

def get_job(job_id):
    with connection() as db:
        return decode_job(db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone())

def jobs():
    with connection() as db:
        return [decode_job(row) for row in db.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT 50")]

def set_job(job_id, status, result=None, error=None):
    with connection() as db:
        db.execute("UPDATE jobs SET status=?, result=?, error=? WHERE id=?",
                   (status, json.dumps(result, ensure_ascii=False) if result is not None else None, error, job_id))

def update_agent(job_id, agent, status, detail):
    with connection() as db:
        row = db.execute("SELECT activity FROM jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            return
        activity = json.loads(row["activity"])
        for item in activity:
            if item["agent"] == agent:
                item.update(status=status, detail=str(detail)[:300])
        db.execute("UPDATE jobs SET activity=? WHERE id=?", (json.dumps(activity), job_id))

def create_session(token_hash, username, expires_at):
    if config.SESSION_DATABASE_URL:
        with session_connection() as db:
            db.execute("DELETE FROM omni_sessions WHERE expires_at <= now()")
            db.execute(
                "INSERT INTO omni_sessions(token_hash,username,expires_at,created_at) "
                "VALUES(%s,%s,%s,now())",
                (token_hash, username, datetime.fromisoformat(expires_at)),
            )
        return
    with session_connection() as db:
        db.execute("INSERT INTO sessions(token_hash,username,expires_at,created_at) VALUES(?,?,?,?)",
                   (token_hash, username, expires_at, now()))

def valid_session(token_hash):
    if config.SESSION_DATABASE_URL:
        with session_connection() as db:
            row = db.execute(
                "SELECT username FROM omni_sessions WHERE token_hash=%s AND expires_at>now()",
                (token_hash,),
            ).fetchone()
        return row["username"] if row else None
    with session_connection() as db:
        row = db.execute("SELECT username FROM sessions WHERE token_hash=? AND expires_at>?",
                         (token_hash, now())).fetchone()
    return dict(row)["username"] if row else None

def revoke_session(token_hash):
    if config.SESSION_DATABASE_URL:
        with session_connection() as db:
            db.execute("DELETE FROM omni_sessions WHERE token_hash=%s", (token_hash,))
        return
    with session_connection() as db:
        db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash,))
