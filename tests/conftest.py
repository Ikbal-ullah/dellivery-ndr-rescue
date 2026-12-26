import os

os.environ["DATABASE_URL"] = "postgresql:///ndr_rescue_test"  # never the real notebook
os.environ["TMS_API_KEY"] = "test-key"
os.environ["EVAL_API"] = "1"
os.environ["CONSOLE_PASSWORD"] = "test-password"
os.environ["WORKER"] = "0"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("GEMINI_API_KEY_BACKUP", None)

import httpx
import pytest

import db
import tms
import writes
from tests.fake_tms import FakeTMS


@pytest.fixture
def notebook():
    db.connect()
    db.run("TRUNCATE conversations, messages, events, writes, brand_settings RESTART IDENTITY CASCADE")
    db.run("DELETE FROM tenants WHERE id <> 0")
    writes._clients.clear()


@pytest.fixture
def courier(notebook, monkeypatch):
    """A fake TMS that every client in the program talks to, with no real waiting."""
    fake = FakeTMS()

    class NoLimit:
        def wait_for_turn(self):
            pass

    monkeypatch.setattr(tms, "_backoff", lambda attempt: 0)
    monkeypatch.setattr(tms, "_limiter_for", lambda key: NoLimit())
    real = tms.TMSClient
    monkeypatch.setattr(
        tms, "TMSClient", lambda key: real(key, transport=httpx.MockTransport(fake.answer))
    )
    return fake


@pytest.fixture(scope="session", autouse=True)
def close_notebook():
    yield
    db.close()
