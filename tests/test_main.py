import os

import psycopg
import pytest
from fastapi.testclient import TestClient

import agent
import db
import writes
from console.routes import metrics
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


def test_rescue_rate_of_those_who_replied_ignores_silent_customers(web, courier):
    courier.add("A1"), courier.add("A2")
    chat = start(web, "A1")
    start(web, "A2")  # never replies
    say(web, chat, "monday evening")
    say(web, chat, "yes")
    numbers = metrics()
    assert (numbers["contacted"], numbers["replied"], numbers["rescued"]) == (2, 1, 1)
    assert (numbers["rescued_percent"], numbers["rescued_of_replied"]) == (50, 100)


def test_reminded_filter_shows_only_reminded_customers(web, courier):
    courier.add("A1"), courier.add("A2")
    start(web, "A1"), start(web, "A2")
    db.run("UPDATE conversations SET reminded_at = now() WHERE awb = 'A1'")
    page = web.get("/console?reminded=1", auth=STAFF).text
    assert "A1</a>" in page and "A2</a>" not in page


def test_start_page_shows_the_login_only_in_test_mode(web, monkeypatch):
    assert "test-password" in web.get("/").text
    monkeypatch.setenv("EVAL_API", "0")
    assert "test-password" not in web.get("/").text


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


def test_practice_record_needs_no_login_but_never_shows_a_real_customer(web, courier):
    courier.add()
    ndr = writes.client_for(0).find_ndr("A1")
    practice, _ = agent.open_chat(0, ndr, "test")
    real, _ = agent.open_chat(0, ndr, "live")
    assert web.get(f"/demo/{practice}").status_code == 200
    assert "Timeline" in web.get(f"/demo/{practice}/record").text
    assert web.get(f"/demo/{real}/record").status_code == 404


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


def test_console_saves_brand_settings(web, courier):
    parcel = courier.add()
    agent.open_chat(0, {**writes.client_for(0).find_ndr("A1"), "brand": parcel["brand"]}, "live")
    assert web.get("/console/brands").status_code == 401
    assert "Plum" in web.get("/console/brands", auth=STAFF).text
    form = {"brand": "Plum", "tone": "warm", "actions": ["rto"], "languages": ["ta", "en"]}
    assert web.post("/console/brands", data=form, auth=STAFF).status_code == 200
    assert agent.rules_for(0, "Plum") == {"tone": "warm", "actions": ["rto"], "languages": ["ta", "en"]}
    assert web.post("/console/brands", data={**form, "languages": []}, auth=STAFF).status_code == 422
