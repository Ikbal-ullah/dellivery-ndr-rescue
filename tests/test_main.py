import os

import psycopg
import pytest
from fastapi.testclient import TestClient

import db
from main import app

STAFF = ("ops", "test-password")


@pytest.fixture
def web(courier):
    with TestClient(app) as client:
        yield client


def start(web, awb="A1", key="judge-key"):
    return web.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": key}).json()


def say(web, chat, text):
    reply = web.post(f"/api/eval/conversations/{chat['conversation_id']}/messages", json={"text": text})
    assert reply.status_code == 200
    return [m["text"] for m in reply.json()["messages"]]


def test_health_says_ok(web):
    assert web.get("/health").json() == {"status": "ok"}


def test_eval_contract_exactly(web, courier):
    courier.add()
    chat = start(web)
    assert set(chat) == {"conversation_id", "messages"} and set(chat["messages"][0]) == {"text"}


def test_eval_is_off_without_the_flag(web, courier, monkeypatch):
    monkeypatch.setenv("EVAL_API", "0")
    assert web.post("/api/eval/conversations", json={"awb": "A1", "tms_api_key": "k"}).status_code == 404


def test_unknown_parcel_and_dead_tms_are_clear_errors_not_500(web, courier):
    body = {"awb": "NOPE", "tms_api_key": "k"}
    assert web.post("/api/eval/conversations", json=body).status_code == 404
    courier.down = True
    assert web.post("/api/eval/conversations", json=body).status_code == 503


def test_two_keys_are_two_accounts(web, courier):
    courier.add()
    start(web, key="one"), start(web, key="two")
    assert len(db.rows("SELECT DISTINCT tenant_id FROM conversations")) == 2


def test_console_needs_the_password(web, courier):
    assert web.get("/console").status_code == 401
    assert web.get("/console", auth=("ops", "wrong")).status_code == 401
    assert web.get("/console", auth=STAFF).status_code == 200


def test_console_shows_the_chat_and_filters_it(web, courier):
    courier.add()
    chat = start(web)
    say(web, chat, "tomorrow <script>alert(1)</script>")
    page = web.get(f"/console/{chat['conversation_id']}", auth=STAFF).text
    assert "A1" in page and "<script>alert(1)" not in page
    assert "A1" in web.get("/console?status=talking&search=A1", auth=STAFF).text
    assert "No conversations match" in web.get("/console?status=ops", auth=STAFF).text


def test_after_takeover_the_bot_is_silent_and_staff_can_write(web, courier):
    courier.add()
    chat = start(web)
    page = f"/console/{chat['conversation_id']}"
    assert web.post(page + "/say", data={"text": "hi"}, auth=STAFF).status_code == 409
    web.post(page + "/takeover", data={"on": "true"}, auth=STAFF)
    assert say(web, chat, "day after tomorrow evening") == []
    web.post(page + "/say", data={"text": "Fatima here"}, auth=STAFF)
    seen = web.get(f"/chat/{chat['conversation_id']}/messages").json()
    assert seen[-1]["sender"] == "staff"
    web.post(page + "/takeover", data={"on": "false"}, auth=STAFF)
    assert say(web, chat, "monday evening") != []


def test_nobody_can_write_after_stop(web, courier):
    courier.add()
    chat = start(web)
    say(web, chat, "STOP")
    page = f"/console/{chat['conversation_id']}"
    web.post(page + "/takeover", data={"on": "true"}, auth=STAFF)
    assert web.post(page + "/say", data={"text": "hi"}, auth=STAFF).status_code == 409


def test_same_web_message_twice_is_handled_once(web, courier):
    courier.add()
    chat = start(web)
    url = f"/chat/{chat['conversation_id']}/messages"
    for _ in range(2):
        web.post(url, json={"text": "tomorrow", "client_id": "same"})
    assert [m["sender"] for m in web.get(url).json()] == ["bot", "customer", "bot"]


def test_start_page_makes_a_demo(web, courier):
    assert web.get("/").status_code == 200


def cut_all_connections():
    """What a database restart does to us: every open connection is dead."""
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as outside:
        outside.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE datname = current_database() AND pid <> pg_backend_pid()")


def test_the_chat_survives_a_database_restart(web, courier):
    courier.add()
    chat = start(web)
    cut_all_connections()
    assert "YES" in say(web, chat, "tomorrow evening")[0]
    cut_all_connections()
    assert "Done" in say(web, chat, "yes")[0]


def test_a_dead_database_is_a_clear_error_not_500(web, monkeypatch):
    def dead(*args):
        raise psycopg.OperationalError("down")

    monkeypatch.setattr(db, "row", dead)
    reply = web.post("/api/eval/conversations/x/messages", json={"text": "hi"})
    assert reply.status_code == 503 and "try again" in reply.json()["error"]
