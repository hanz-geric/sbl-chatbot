
import json
import socket
import sqlite3

import pytest

import app
from app import format_answer
from replies import NO_RESULTS_REPLY


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()
    return app.app.test_client()


def bot_messages():
    with app.get_db() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT * FROM messages WHERE role = 'bot'"
            ).fetchall()
        ]


def test_markdown_bullets_and_bold_become_html_list():
    assert format_answer("You need:\n*   Barangay clearance\n* **Police** clearance") == \
        "You need:\n<ul><li>Barangay clearance</li><li><strong>Police</strong> clearance</li></ul>"


def test_html_in_answer_is_escaped():
    assert format_answer("<script>alert(1)</script>") == \
        "&lt;script&gt;alert(1)&lt;/script&gt;"


def test_ask_saves_answer_with_sources_and_seconds(client, monkeypatch):
    sources = [
        {"title": "01.2 DTI", "status": "VERIFIED", "url": ""}
    ]

    monkeypatch.setattr(
        app,
        "answer_with_path",
        lambda question: ("DTI registration information.", sources, "answer", "passages"),
    )

    response = client.post(
        "/ask",
        data={"question": "How do I register my business name?"},
    )

    assert response.mimetype == "text/plain"
    reply = response.get_data(as_text=True)
    # The reader gets the answer exactly as answer.py gives it, with no wording of ours
    # around it, and what is saved is exactly what was shown.
    assert reply == "DTI registration information."

    [bot] = bot_messages()
    assert bot["content"] == reply
    assert json.loads(bot["sources"]) == {"path": "passages", "items": sources}
    assert bot["response_time"] is not None


def test_ask_saves_no_match_without_sources(client, monkeypatch):
    monkeypatch.setattr(
        app,
        "answer_with_path",
        lambda question: (NO_RESULTS_REPLY, [], "no_match", ""),
    )

    response = client.post(
        "/ask",
        data={"question": "Hello!"},
    )

    assert response.mimetype == "text/plain"
    assert response.get_data(as_text=True) == NO_RESULTS_REPLY

    [bot] = bot_messages()
    assert bot["content"] == NO_RESULTS_REPLY
    assert bot["sources"] is None
    assert bot["response_time"] is not None


def test_empty_question_returns_existing_validation_message(client):
    response = client.post("/ask", data={"question": "   "})

    assert response.get_json() == {
        "status": "failed",
        "message": "Please type a question.",
    }
    assert bot_messages() == []


def test_too_long_question_returns_existing_validation_message(client):
    question = "a" * (app.MAX_QUESTION_LENGTH + 1)

    response = client.post("/ask", data={"question": question})

    assert response.get_json() == {
        "status": "failed",
        "message": f"Please keep your question under {app.MAX_QUESTION_LENGTH} characters.",
    }
    assert bot_messages() == []


def test_question_box_is_limited_to_max_question_length(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()

    html = app.app.test_client().get("/").get_data(as_text=True)

    assert f'maxlength="{app.MAX_QUESTION_LENGTH}"' in html


def test_response_time_is_labelled(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()

    client = app.app.test_client()

    with client.session_transaction() as s:
        s["sid"] = "test"

    app.save_message("test", "bot", "Hello", None, 12.3)

    html = client.get("/messages").get_data(as_text=True)

    assert "Answered in 12.3 s" in html


def messages_html(tmp_path, monkeypatch, sources, path="passages", content="Answer"):
    """The /messages HTML for one saved bot reply.

    `path` is the answer path #61 saves beside the sources; `path=None` writes the plain
    list a row saved before #61 holds, so both shapes stay covered.
    """
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()

    client = app.app.test_client()

    with client.session_transaction() as s:
        s["sid"] = "test"

    saved = sources if path is None else {"path": path, "items": sources}
    app.save_message("test", "bot", content, json.dumps(saved) if sources else None, 9.3)

    return client.get("/messages").get_data(as_text=True)


def test_answer_card_shows_main_sources_without_status_tags(
    tmp_path, monkeypatch
):
    html = messages_html(tmp_path, monkeypatch, [
        {
            "title": "BNRS FAQ",
            "status": "VERIFIED, AUTO-EXTRACTED",
            "url": "https://bnrs.dti.gov.ph/faq",
            "checked": "2026-11-30",
        },
        {
            "title": "DTI programs",
            "status": "VERIFIED",
            "url": "",
        },
    ])

    assert 'class="answer-card"' in html
    assert "From:" in html
    assert "BNRS FAQ" in html
    assert "DTI programs" in html
    assert "VERIFIED" not in html


def test_section_numbers_are_removed_from_source_titles(tmp_path, monkeypatch):
    html = messages_html(tmp_path, monkeypatch, [
        {
            "title": "08.3 Topics not covered: refer to the office",
            "status": "VERIFIED",
            "url": "",
        },
        {
            "title": "02.1A Official eBPLS portal",
            "status": "VERIFIED",
            "url": "",
        },
        {
            "title": "07. Marketing and Business Management",
            "status": "VERIFIED",
            "url": "",
        },
    ])

    assert "Topics not covered: refer to the office" in html
    assert "08.3" not in html
    assert "02.1A" not in html
    assert "07." not in html


def test_new_chat_starts_empty_and_keeps_old_messages(client, monkeypatch):
    monkeypatch.setattr(
        app,
        "answer_with_path",
        lambda question: ("Answer.", [], "no_match", ""),
    )

    client.post("/ask", data={"question": "First chat question"})
    with client.session_transaction() as state:
        old_chat = state["chat"]

    response = client.post("/chats/new")

    assert response.get_json() == {"status": "ok"}
    with client.session_transaction() as state:
        new_chat = state["chat"]
    assert new_chat != old_chat
    assert client.get("/messages").get_data(as_text=True).find("First chat question") == -1

    with app.get_db() as db:
        old_messages = db.execute(
            "SELECT * FROM messages WHERE session_id = ?", (old_chat,)
        ).fetchall()
    assert len(old_messages) == 2


def test_delete_chat_removes_only_current_chat_and_row(client, monkeypatch):
    monkeypatch.setattr(
        app,
        "answer_with_path",
        lambda question: ("Answer.", [], "no_match", ""),
    )

    client.post("/ask", data={"question": "Delete me"})
    with client.session_transaction() as state:
        old_chat = state["chat"]

    client.post("/chats/new")
    with client.session_transaction() as state:
        current_chat = state["chat"]
    client.post("/ask", data={"question": "Keep me"})

    response = client.post("/chats/delete")

    assert response.get_json() == {"status": "ok"}
    with app.get_db() as db:
        assert db.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ?",
            (old_chat,),
        ).fetchone()[0] == 2
        assert db.execute(
            "SELECT COUNT(*) FROM conversations WHERE id = ?",
            (old_chat,),
        ).fetchone()[0] == 1
        assert db.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ?",
            (current_chat,),
        ).fetchone()[0] == 0
        assert db.execute(
            "SELECT COUNT(*) FROM conversations WHERE id = ?",
            (current_chat,),
        ).fetchone()[0] == 0


def test_browser_cannot_delete_another_owner_conversation(client):
    with client.session_transaction() as state:
        state["sid"] = "owner-a"
        state["chat"] = "owner-b-chat"

    with app.get_db() as db:
        db.execute(
            "INSERT INTO conversations(id, owner, title) VALUES(?,?,?)",
            ("owner-b-chat", "owner-b", "Other chat"),
        )
        db.execute(
            "INSERT INTO messages(session_id, role, content) VALUES(?,?,?)",
            ("owner-b-chat", "user", "Private question"),
        )

    response = client.post("/chats/delete")

    assert response.get_json() == {"status": "ok"}
    with app.get_db() as db:
        assert db.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ?",
            ("owner-b-chat",),
        ).fetchone()[0] == 1
        assert db.execute(
            "SELECT COUNT(*) FROM conversations WHERE id = ?",
            ("owner-b-chat",),
        ).fetchone()[0] == 1


def test_first_question_creates_conversation_with_40_character_title(client, monkeypatch):
    monkeypatch.setattr(
        app,
        "answer_with_path",
        lambda question: ("Answer.", [], "no_match", ""),
    )
    question = "A" * 50

    client.post("/ask", data={"question": question})

    with client.session_transaction() as state:
        chat_id = state["chat"]
        owner = state["sid"]
    with app.get_db() as db:
        conversation = db.execute(
            "SELECT * FROM conversations WHERE id = ?", (chat_id,)
        ).fetchone()
    assert conversation is not None
    assert conversation["title"] == "A" * 40
    assert conversation["owner"] == owner


def test_existing_database_messages_remain_visible(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    db = sqlite3.connect(app.DB_PATH)
    db.execute("""
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            sources TEXT,
            response_time REAL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute(
        "INSERT INTO messages(session_id, role, content) VALUES(?,?,?)",
        ("old-owner", "user", "Old question"),
    )
    db.commit()
    db.close()

    app.create_table()
    client = app.app.test_client()
    with client.session_transaction() as state:
        state["sid"] = "old-owner"

    html = client.get("/").get_data(as_text=True)

    assert "Old question" in html


def test_header_chat_buttons_and_mobile_layout_are_present(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()

    html = app.app.test_client().get("/").get_data(as_text=True)

    assert 'id="newChatButton"' in html
    assert 'id="deleteChatButton"' in html
    assert "Delete this chat? This can&#39;t be undone." in html or "Delete this chat? This can't be undone." in html
    assert "@media (max-width: 600px)" in html


def add_conversation(chat_id, owner, title, created_at, question=None):
    with app.get_db() as db:
        db.execute(
            "INSERT INTO conversations(id, owner, title, created_at) VALUES(?,?,?,?)",
            (chat_id, owner, title, created_at),
        )
        if question:
            db.execute(
                "INSERT INTO messages(session_id, role, content) VALUES(?,?,?)",
                (chat_id, "user", question),
            )


def sign_in(client, owner, chat=None):
    with client.session_transaction() as state:
        state["sid"] = owner
        state["chat"] = chat or owner


def test_chat_list_shows_only_this_browsers_conversations_newest_first(client):
    sign_in(client, "owner-a")
    add_conversation("a-old", "owner-a", "Oldest question", "2026-11-01 08:00:00")
    add_conversation("a-new", "owner-a", "Newest question", "2026-11-03 08:00:00")
    add_conversation("a-mid", "owner-a", "Middle question", "2026-11-02 08:00:00")
    add_conversation("b-1", "owner-b", "Someone else's question", "2026-11-04 08:00:00")

    html = client.get("/chats").get_data(as_text=True)

    assert "Someone else" not in html
    assert html.index("Newest question") < html.index("Middle question") < html.index("Oldest question")


def test_the_open_conversation_is_highlighted_and_titles_are_escaped(client):
    sign_in(client, "owner-a", chat="a-2")
    add_conversation("a-1", "owner-a", "First", "2026-11-01 08:00:00")
    add_conversation("a-2", "owner-a", "<b>Second</b>", "2026-11-02 08:00:00")

    html = client.get("/chats").get_data(as_text=True)

    assert "&lt;b&gt;Second&lt;/b&gt;" in html
    assert "<b>Second</b>" not in html
    assert html.count('class="chat-item current"') == 1
    assert html.index("current") < html.index("Second") < html.index("First")


def test_opening_another_owners_conversation_is_refused(client):
    sign_in(client, "owner-a", chat="a-1")
    add_conversation("a-1", "owner-a", "Mine", "2026-11-01 08:00:00", question="My private question")
    add_conversation("b-1", "owner-b", "Theirs", "2026-11-02 08:00:00", question="Their private question")

    response = client.post("/chats/b-1/open")

    assert response.status_code == 404
    with client.session_transaction() as state:
        assert state["chat"] == "a-1"
    assert "Their private question" not in client.get("/messages").get_data(as_text=True)


def test_opening_a_conversation_switches_what_messages_returns(client):
    sign_in(client, "owner-a", chat="a-1")
    add_conversation("a-1", "owner-a", "One", "2026-11-01 08:00:00", question="Question in chat one")
    add_conversation("a-2", "owner-a", "Two", "2026-11-02 08:00:00", question="Question in chat two")

    response = client.post("/chats/a-2/open")

    assert response.get_json() == {"status": "ok"}
    html = client.get("/messages").get_data(as_text=True)
    assert "Question in chat two" in html
    assert "Question in chat one" not in html


def test_deleting_from_the_list_removes_only_that_conversation(client):
    sign_in(client, "owner-a", chat="a-1")
    add_conversation("a-1", "owner-a", "One", "2026-11-01 08:00:00", question="Question in chat one")
    add_conversation("a-2", "owner-a", "Two", "2026-11-02 08:00:00", question="Question in chat two")
    add_conversation("b-1", "owner-b", "Theirs", "2026-11-03 08:00:00", question="Their question")

    assert client.post("/chats/b-1/delete").status_code == 404
    assert client.post("/chats/a-2/delete").get_json() == {"status": "ok"}

    with app.get_db() as db:
        ids = {row["id"] for row in db.execute("SELECT id FROM conversations")}
        kept = {row["session_id"] for row in db.execute("SELECT session_id FROM messages")}
    assert ids == {"a-1", "b-1"}
    assert kept == {"a-1", "b-1"}
    with client.session_transaction() as state:
        assert state["chat"] == "a-1"


def test_deleting_the_open_conversation_starts_a_new_chat(client):
    sign_in(client, "owner-a", chat="a-1")
    add_conversation("a-1", "owner-a", "One", "2026-11-01 08:00:00", question="Question in chat one")

    client.post("/chats/a-1/delete")

    with client.session_transaction() as state:
        assert state["chat"] != "a-1"
    assert "Question in chat one" not in client.get("/messages").get_data(as_text=True)


def test_page_has_the_sidebar_and_phone_menu_button(client):
    html = client.get("/").get_data(as_text=True)

    assert 'id="chatList"' in html
    assert 'id="menuButton"' in html
    assert "confirm(" in html


def test_page_says_answers_are_not_legal_or_financial_advice(client):
    html = client.get("/").get_data(as_text=True)

    assert "not legal or financial advice" in html


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_a_port_that_cannot_be_used_is_skipped_for_the_next_one():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        blocked = taken.getsockname()[1]
        open_port = free_port()

        assert app.usable_port((blocked, open_port)) == open_port


def test_the_usual_port_is_kept_when_it_can_be_used():
    open_port = free_port()

    assert app.usable_port((open_port, 1)) == open_port


def test_a_free_port_is_found_when_no_candidate_can_be_used():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        blocked = taken.getsockname()[1]

        port = app.usable_port((blocked,))

    assert port not in (0, blocked)


def test_a_fact_source_shows_the_date_it_was_checked(client):
    with client.session_transaction() as state:
        state["sid"] = "owner-a"
        state["chat"] = "owner-a"
    sources = [{"title": "01.2 DTI", "status": "VERIFIED", "url": "", "checked": "2026-11-29"}]
    app.save_message("owner-a", "bot", "The fee is PHP 500.", json.dumps(sources))

    assert "(checked 2026-11-29)" in client.get("/messages").get_data(as_text=True)


def test_a_related_source_is_labelled_and_links_to_its_page(client):
    sign_in(client, "owner-a")
    sources = [
        {"title": "01.2 DTI business name registration", "status": "VERIFIED", "url": "", "checked": "2026-11-24"},
        {"title": "BNRS FAQ", "status": "VERIFIED", "url": "https://bnrs.dti.gov.ph/faq", "related": True},
    ]
    app.save_message("owner-a", "bot", "Register with DTI.", json.dumps(sources))

    html = client.get("/messages").get_data(as_text=True)

    assert "(checked 2026-11-24)" in html
    assert 'href="https://bnrs.dti.gov.ph/faq"' in html
    assert "Related" in html


def test_the_guided_checklist_is_saved_as_a_bot_message(client, monkeypatch):
    sign_in(client, "owner-a")
    # The source lookup reads the index, which another test module stubs out, so give the
    # route its own: this test is about saving the checklist, not about retrieval.
    monkeypatch.setattr(app, "find_source",
                        lambda source_id: {"title": "source " + source_id, "status": "VERIFIED", "url": ""})

    response = client.post("/guide", data={"type": "sole", "food": "no", "location": "Baguio City"})

    assert response.mimetype == "text/plain"
    text = response.get_data(as_text=True)
    assert "DTI business name registration" in text
    assert "BIR registration" in text
    [bot] = [m for m in app.get_messages("owner-a") if m["role"] == "bot"]
    assert bot["content"] == text
    assert bot["sources"], "the checklist saves the facts' sources"


def test_the_guided_checklist_refuses_a_choice_it_does_not_know(client):
    sign_in(client, "owner-a")

    response = client.post("/guide", data={"type": "franchise", "food": "no", "location": "Baguio City"})

    assert response.get_json()["status"] == "failed"
    assert app.get_messages("owner-a") == []

def test_an_answer_renders_a_card_with_where_it_came_from(tmp_path, monkeypatch):
    html = messages_html(tmp_path, monkeypatch, [
        {
            "title": "01.2 DTI business name registration",
            "status": "VERIFIED",
            "url": "https://bnrs.dti.gov.ph/faq",
            "checked": "2026-11-24",
        },
    ])

    assert 'class="answer-card"' in html
    assert "From:" in html
    assert 'href="https://bnrs.dti.gov.ph/faq"' in html
    assert ">DTI business name registration</a>" in html
    assert "(checked 2026-11-24)" in html


def test_the_card_holds_the_answer_text(tmp_path, monkeypatch):
    """The issue asks for the answer inside the card, not above it."""
    html = messages_html(
        tmp_path, monkeypatch,
        [{"title": "01.2 DTI business name registration", "status": "", "url": ""}],
        content="The fee is PHP 500.",
    )

    inside_card = html.split('class="answer-card"')[1]
    # The answer sits between the top of the card and its From line, not above the card.
    assert "The fee is PHP 500." in inside_card.split('class="answer-source"')[0]
    assert "The fee is PHP 500." not in html.split('class="answer-card"')[0]


def test_the_card_says_which_path_answered(tmp_path, monkeypatch):
    source = [{"title": "01.2 DTI business name registration", "status": "", "url": ""}]

    facts_html = messages_html(tmp_path / "a", monkeypatch, source, path="fact")
    penalty_html = messages_html(tmp_path / "b", monkeypatch, source, path="penalty_fact")
    passages_html = messages_html(tmp_path / "c", monkeypatch, source, path="passages")

    assert "From the facts" in facts_html and "From the knowledge base" not in facts_html
    assert "From the facts" in penalty_html
    assert "From the knowledge base" in passages_html and "From the facts" not in passages_html


def test_a_reply_with_no_sources_stays_a_plain_bubble(tmp_path, monkeypatch):
    """Off-topic and no-match replies save no sources, so they get no card."""
    html = messages_html(tmp_path, monkeypatch, [],
                         content="I can only answer questions about business in Baguio and Benguet.")

    assert 'class="answer-card"' not in html
    assert 'class="bot"' in html
    assert "From:" not in html


def test_the_card_keeps_the_related_pages_out_of_the_main_sources(tmp_path, monkeypatch):
    html = messages_html(tmp_path, monkeypatch, [
        {"title": "01.2 DTI business name registration", "status": "", "url": ""},
        {"title": "01.3 Renewal", "status": "", "url": "", "related": True},
    ])

    before_details, _, inside_details = html.partition("<details")
    assert "DTI business name registration" in before_details
    assert "Renewal" not in before_details
    assert "Related official pages (1)" in inside_details
    assert "Renewal" in inside_details


def test_the_card_names_the_other_main_sources(tmp_path, monkeypatch):
    html = messages_html(tmp_path, monkeypatch, [
        {"title": "01.2 DTI business name registration", "status": "", "url": ""},
        {"title": "02.1A Official eBPLS portal", "status": "", "url": ""},
    ])

    assert "Other sources:" in html
    assert "Official eBPLS portal" in html


def test_a_message_saved_before_the_card_still_renders(tmp_path, monkeypatch):
    """A pre-#61 row holds a plain list and no path: the card shows no label."""
    html = messages_html(tmp_path, monkeypatch, [
        {
            "title": "01.2 DTI business name registration",
            "status": "VERIFIED",
            "url": "",
            "checked": "2026-11-24",
        },
    ], path=None)

    assert 'class="answer-card"' in html
    assert "From:" in html
    assert "DTI business name registration" in html.split('class="answer-source"')[1]
    assert "(checked 2026-11-24)" in html
    assert "From the facts" not in html
    assert "From the knowledge base" not in html


def test_ask_saves_the_answer_path_beside_the_sources(client, monkeypatch):
    sources = [{"title": "01.2 DTI business name registration", "status": "", "url": ""}]
    monkeypatch.setattr(app, "answer_with_path",
                        lambda question: ("The fee is PHP 500.", sources, "answer", "fact"))

    sign_in(client, "owner-a")
    client.post("/ask", data={"question": "How much is the DTI fee?"})

    bot = app.get_messages("owner-a")[-1]
    assert bot["path"] == "fact"
    assert bot["own_sources"] == sources
    assert bot["related_sources"] == []


def test_a_last_table_row_without_its_closing_bar_stays_in_the_table():
    # Found in the browser (2026-12-03): "Where to go for help" showed its last row, the Baguio PLD,
    # below the table as plain text with bars, because the row had lost its closing "|".
    from app import format_answer

    html = str(format_answer("| Office | Contact |\n|---|---|\n| DTI | Cariño Street |\n| PLD | City Hall"))

    assert "<td>PLD</td><td>City Hall</td>" in html
    assert "|" not in html
