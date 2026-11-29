
import json

import pytest

import app
from app import format_answer
from generator import NO_RESULTS_REPLY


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
        "answer",
        lambda question: ("DTI registration information.", sources, "answer"),
    )

    response = client.post(
        "/ask",
        data={"question": "How do I register my business name?"},
    )

    assert response.mimetype == "text/plain"
    assert response.get_data(as_text=True) == "DTI registration information."

    [bot] = bot_messages()
    assert bot["content"] == "DTI registration information."
    assert json.loads(bot["sources"]) == sources
    assert bot["response_time"] is not None


def test_ask_saves_no_match_without_sources(client, monkeypatch):
    monkeypatch.setattr(
        app,
        "answer",
        lambda question: (NO_RESULTS_REPLY, [], "no_match"),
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


def messages_html(tmp_path, monkeypatch, sources):
    monkeypatch.setattr(app, "DB_PATH", tmp_path / "chat.db")
    app.create_table()

    client = app.app.test_client()

    with client.session_transaction() as s:
        s["sid"] = "test"

    app.save_message("test", "bot", "Answer", json.dumps(sources), 9.3)

    return client.get("/messages").get_data(as_text=True)


def test_sources_are_collapsed_with_a_count_and_no_status_tag(tmp_path, monkeypatch):
    html = messages_html(tmp_path, monkeypatch, [
        {
            "title": "BNRS FAQ",
            "status": "VERIFIED, AUTO-EXTRACTED",
            "url": "https://bnrs.dti.gov.ph/faq",
        },
        {
            "title": "DTI programs",
            "status": "VERIFIED",
            "url": "",
        },
    ])

    assert "<details" in html
    assert "<summary>Sources (2)</summary>" in html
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
