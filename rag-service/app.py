import json
import re
import secrets
import socket
import sqlite3
import time
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, request, session
from markupsafe import Markup, escape

from answer import answer_with_path, find_source
import guide

BASE = Path(__file__).parent
DB_PATH = BASE / "chat.db"
SECRET_KEY = "sbl-chatbot-local"
MAX_QUESTION_LENGTH = 500
PORT = 5000
# Windows can reserve port 5000 for its own services; app.run() then stops with "An attempt was
# made to access a socket in a way forbidden by its access permissions" (found on a team laptop,
# 2026-12-10). These are tried next, in order.
FALLBACK_PORTS = (5055, 8000, 8080)

app = Flask(__name__)
app.secret_key = SECRET_KEY


def table_html(block):
    """A markdown table as an HTML table: the first row is the header, the |---| row is dropped."""
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in block.strip().split("\n")]
    rows = [row for row in rows if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in row)]
    head = "".join(f"<th>{cell}</th>" for cell in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows[1:])
    return f"<table><tr>{head}</tr>{body}</table>"


def format_answer(text):
    text = str(escape(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    # A row starts with a bar and has one more; its closing bar may be missing (2026-12-03).
    text = re.sub(r"(?m)(?:^[ \t]*\|[^\n]*\|[^\n]*$\n?)+", lambda m: table_html(m.group(0)) + "\n", text)
    text = re.sub(r"^[ \t]*[*-][ \t]+(.*)$", r"<li>\1</li>", text, flags=re.M)
    text = re.sub(r"(?:<li>.*</li>\n?)+", lambda m: "<ul>" + m.group(0).replace("\n", "") + "</ul>", text)
    # Numbered steps: "1. Do this" lines become an ordered list.
    text = re.sub(r"^[ \t]*\d+[.)][ \t]+(.*)$", r"<oli>\1</oli>", text, flags=re.M)
    text = re.sub(r"(?:<oli>.*</oli>\n?)+",
                  lambda m: "<ol>" + m.group(0).replace("\n", "").replace("oli>", "li>") + "</ol>", text)
    return Markup(text)


def source_title(title):
    return re.sub(r"^\d\d(?:\.\d*[A-Z]?)?\s+", "", title)


app.jinja_env.filters["answer"] = format_answer
app.jinja_env.filters["source_title"] = source_title


def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def create_table():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user', 'bot')),
                content TEXT NOT NULL,
                sources TEXT,
                response_time REAL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                owner TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        old_chats = db.execute(
            "SELECT DISTINCT session_id FROM messages"
        ).fetchall()
        for old_chat in old_chats:
            chat_id = old_chat["session_id"]
            first = db.execute(
                "SELECT content FROM messages WHERE session_id = ? AND role = 'user' ORDER BY id ASC LIMIT 1",
                (chat_id,),
            ).fetchone()
            title = first["content"][:40] if first else "Existing conversation"
            db.execute(
                "INSERT OR IGNORE INTO conversations(id, owner, title) VALUES(?,?,?)",
                (chat_id, chat_id, title),
            )


def save_message(session_id, role, content, sources=None, response_time=None):
    with get_db() as db:
        db.execute(
            "INSERT INTO messages(session_id, role, content, sources, response_time) VALUES(?,?,?,?,?)",
            (session_id, role, content, sources, response_time),
        )


def get_messages(session_id):
    with get_db() as db:
        rows = db.execute("SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC", (session_id,)).fetchall()
    messages = [dict(row) for row in rows]
    for message in messages:
        saved = json.loads(message["sources"]) if message["sources"] else []
        # #61 saves {"path": ..., "items": [...]}; a row written before it is a plain list.
        message["sources"] = saved.get("items", []) if isinstance(saved, dict) else saved
        message["path"] = saved.get("path", "") if isinstance(saved, dict) else ""
        # The card names the answer's own sources and collapses the related ones (#56, #61).
        message["own_sources"] = [s for s in message["sources"] if not s.get("related")]
        message["related_sources"] = [s for s in message["sources"] if s.get("related")]
    return messages


def get_session_id():
    if "sid" not in session:
        session["sid"] = secrets.token_hex(16)
    return session["sid"]


def get_chat_id():
    owner = get_session_id()
    if "chat" not in session:
        session["chat"] = owner
    chat_id = session["chat"]
    with get_db() as db:
        owned = db.execute(
            "SELECT id FROM conversations WHERE id = ? AND owner = ?",
            (chat_id, owner),
        ).fetchone()
    if chat_id != owner and not owned:
        with get_db() as db:
            existing_row = db.execute(
                "SELECT id FROM conversations WHERE id = ?",
                (chat_id,),
            ).fetchone()
        if existing_row:
            session["chat"] = secrets.token_hex(16)
    return session["chat"]


def create_conversation(owner, chat_id, title):
    with get_db() as db:
        db.execute(
            "INSERT OR IGNORE INTO conversations(id, owner, title) VALUES(?,?,?)",
            (chat_id, owner, title[:40]),
        )


def get_chats(owner):
    # Newest first; created_at has one-second resolution, so rowid breaks ties.
    with get_db() as db:
        rows = db.execute(
            "SELECT id, title FROM conversations WHERE owner = ? ORDER BY created_at DESC, rowid DESC",
            (owner,),
        ).fetchall()
    return [dict(row) for row in rows]


def owns_chat(owner, chat_id):
    with get_db() as db:
        return db.execute(
            "SELECT id FROM conversations WHERE id = ? AND owner = ?",
            (chat_id, owner),
        ).fetchone() is not None


def not_found():
    return jsonify({"status": "failed", "message": "Chat not found."}), 404


@app.get("/")
def index():
    chat_id = get_chat_id()
    return render_template("index.html", messages=get_messages(chat_id), chats=get_chats(get_session_id()), current_chat=chat_id)


@app.get("/chats")
def chats():
    chat_id = get_chat_id()
    return render_template("chat_list.html", chats=get_chats(get_session_id()), current_chat=chat_id)


@app.post("/chats/<chat_id>/open")
def open_chat(chat_id):
    if not owns_chat(get_session_id(), chat_id):
        return not_found()
    session["chat"] = chat_id
    return jsonify({"status": "ok"})


@app.post("/chats/<chat_id>/delete")
def delete_chat_from_list(chat_id):
    if not owns_chat(get_session_id(), chat_id):
        return not_found()
    with get_db() as db:
        db.execute("DELETE FROM messages WHERE session_id = ?", (chat_id,))
        db.execute("DELETE FROM conversations WHERE id = ?", (chat_id,))
    if session.get("chat") == chat_id:
        session["chat"] = secrets.token_hex(16)
    return jsonify({"status": "ok"})


@app.get("/messages")
def messages():
    chat_id = get_chat_id()
    return render_template("messages.html", messages=get_messages(chat_id))


@app.post("/chats/new")
def new_chat():
    get_session_id()
    session["chat"] = secrets.token_hex(16)
    return jsonify({"status": "ok"})


@app.post("/chats/delete")
def delete_chat():
    owner = get_session_id()
    chat_id = get_chat_id()
    with get_db() as db:
        owned = db.execute(
            "SELECT id FROM conversations WHERE id = ? AND owner = ?",
            (chat_id, owner),
        ).fetchone()
        if owned:
            db.execute("DELETE FROM messages WHERE session_id = ?", (chat_id,))
            db.execute("DELETE FROM conversations WHERE id = ?", (chat_id,))
    session["chat"] = secrets.token_hex(16)
    return jsonify({"status": "ok"})


@app.post("/ask")
def ask():
    owner = get_session_id()
    chat_id = get_chat_id()
    question = request.form.get("question", "").strip()
    if not question:
        return jsonify({"status": "failed", "message": "Please type a question."})
    if len(question) > MAX_QUESTION_LENGTH:
        return jsonify({"status": "failed", "message": f"Please keep your question under {MAX_QUESTION_LENGTH} characters."})

    with get_db() as db:
        existing = db.execute(
            "SELECT id FROM conversations WHERE id = ?",
            (chat_id,),
        ).fetchone()
    if not existing:
        create_conversation(owner, chat_id, question)

    save_message(chat_id, "user", question)
    start = time.time()
    text, sources, kind, path = answer_with_path(question)
    seconds = round(time.time() - start, 2)
    # Sources are shown only under a real answer, never under a fixed reply.
    saved_sources = json.dumps({"path": path, "items": sources}) if kind == "answer" and sources else None
    save_message(chat_id, "bot", text, saved_sources, seconds)
    return Response(text, mimetype="text/plain")


@app.post("/guide")
def guided_checklist():
    """The "Start a business" checklist for the three choices (#62)."""
    owner = get_session_id()
    chat_id = get_chat_id()
    business_type = request.form.get("type", "")
    location = request.form.get("location", "")
    sells_food = request.form.get("food", "") == "yes"
    if business_type not in guide.REGISTRY or location not in guide.LOCATIONS:
        return jsonify({"status": "failed", "message": "Please choose from the buttons shown."})

    steps = guide.checklist(business_type, sells_food, location, find_source=find_source)
    text = guide.as_text(steps, location)
    sources = guide.all_sources(steps)
    with get_db() as db:
        existing = db.execute("SELECT id FROM conversations WHERE id = ?", (chat_id,)).fetchone()
    if not existing:
        create_conversation(owner, chat_id, "Start a business")
    save_message(chat_id, "user", f"Start a business: {business_type}, food {request.form.get('food', 'no')}, {location}")
    save_message(chat_id, "bot", text, json.dumps(sources) if sources else None)
    return Response(text, mimetype="text/plain")


def usable_port(candidates=(PORT, *FALLBACK_PORTS)):
    """The first of the candidate ports this laptop lets the app listen on at 127.0.0.1. If none
    can be used, any free port the system offers."""
    for port in candidates:
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


create_table()

if __name__ == "__main__":
    port = usable_port()
    if port != PORT:
        print(f"Port {PORT} cannot be used on this computer, so the app is using port {port} instead.")
    print(f"Open http://127.0.0.1:{port}/ in your browser.")
    app.run(host="127.0.0.1", port=port)
