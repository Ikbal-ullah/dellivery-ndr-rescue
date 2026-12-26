"""The notebook: everything we must not forget lives in Postgres."""

import os
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

TABLES = """
CREATE TABLE IF NOT EXISTS tenants (
    id       SERIAL PRIMARY KEY,
    api_key  TEXT UNIQUE            -- empty for our own account: that key stays in .env
);
INSERT INTO tenants (id, api_key) VALUES (0, NULL) ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS conversations (
    id            TEXT PRIMARY KEY,
    tenant_id     INTEGER NOT NULL REFERENCES tenants(id),
    source        TEXT NOT NULL,                  -- live (found by us) or test (eval, demo)
    ndr_id        TEXT NOT NULL,
    awb           TEXT NOT NULL,
    brand         TEXT NOT NULL,
    reason_code   TEXT NOT NULL,
    customer      JSONB NOT NULL,                 -- name and phone, for the ops desk only
    address       JSONB NOT NULL,
    language      TEXT,                           -- empty until we know it
    status        TEXT NOT NULL DEFAULT 'waiting',
    pending       JSONB,                          -- what we asked the customer to confirm
    outcome       TEXT,                           -- the last fix the TMS showed us
    human         BOOLEAN NOT NULL DEFAULT FALSE, -- a person took over, the bot is silent
    misses        INTEGER NOT NULL DEFAULT 0,     -- messages in a row we did not understand
    ai_cost_inr   DOUBLE PRECISION NOT NULL DEFAULT 0,
    failed_at     TIMESTAMPTZ,
    opened_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    reminded_at   TIMESTAMPTZ,
    resolved_at   TIMESTAMPTZ
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_chat_per_ndr
    ON conversations (tenant_id, ndr_id) WHERE source = 'live';
CREATE INDEX IF NOT EXISTS conversations_by_status ON conversations (status, opened_at);
CREATE INDEX IF NOT EXISTS conversations_by_phone ON conversations (tenant_id, (customer->>'phone'));

CREATE TABLE IF NOT EXISTS messages (
    id               BIGSERIAL PRIMARY KEY,
    conversation_id  TEXT NOT NULL REFERENCES conversations(id),
    sender           TEXT NOT NULL,               -- bot, customer or staff
    text             TEXT NOT NULL,
    client_id        TEXT,                        -- the same id twice means the same message twice
    handled          BOOLEAN NOT NULL DEFAULT TRUE,
    at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (conversation_id, client_id)
);
CREATE INDEX IF NOT EXISTS messages_unhandled ON messages (at) WHERE NOT handled;

CREATE TABLE IF NOT EXISTS events (
    id               BIGSERIAL PRIMARY KEY,
    conversation_id  TEXT NOT NULL REFERENCES conversations(id),
    kind             TEXT NOT NULL,
    detail           TEXT NOT NULL DEFAULT '',
    at               TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS events_by_conversation ON events (conversation_id, id);

CREATE TABLE IF NOT EXISTS writes (
    id               BIGSERIAL PRIMARY KEY,
    conversation_id  TEXT NOT NULL REFERENCES conversations(id),
    tenant_id        INTEGER NOT NULL,
    awb              TEXT NOT NULL,
    kind             TEXT NOT NULL,
    body             JSONB NOT NULL,
    idempotency_key  TEXT NOT NULL UNIQUE,
    status           TEXT NOT NULL DEFAULT 'pending',
    error            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS writes_by_parcel ON writes (tenant_id, awb, id);

CREATE TABLE IF NOT EXISTS brand_settings (       -- no row means: plain tone, everything allowed
    tenant_id  INTEGER NOT NULL,
    brand      TEXT NOT NULL,
    tone       TEXT NOT NULL,                     -- plain or warm
    actions    TEXT[] NOT NULL,                   -- what the bot may do by itself
    languages  TEXT[] NOT NULL,                   -- the first one is used for everybody else
    PRIMARY KEY (tenant_id, brand)
);
"""

_work = None  # for quick reads and saves
_locks = None  # a connection is held here for as long as one parcel is being handled


def connect():
    """Open the notebook. Called once, when the program starts."""
    global _work, _locks
    if _work is None:
        url = os.environ["DATABASE_URL"]
        _work = ConnectionPool(
            url, min_size=1, max_size=10, open=True, timeout=10, kwargs={"row_factory": dict_row},
            check=ConnectionPool.check_connection,  # after a database restart, drop dead connections
        )
        _locks = ConnectionPool(url, min_size=1, max_size=20, open=True, timeout=120,
                                check=ConnectionPool.check_connection)
        with transaction() as t:
            t.execute(TABLES)


def close():
    global _work, _locks
    if _work is not None:
        _work.close()
        _locks.close()
        _work = _locks = None


@contextmanager
def transaction():
    """All the changes inside are saved together, or none of them are."""
    with _work.connection() as connection:
        yield connection


def rows(sql, *values):
    with transaction() as t:
        return t.execute(sql, values).fetchall()


def row(sql, *values):
    with transaction() as t:
        return t.execute(sql, values).fetchone()


def run(sql, *values):
    with transaction() as t:
        t.execute(sql, values)


def log(conversation_id, kind, detail=""):
    """Add one line to the parcel's timeline."""
    run(
        "INSERT INTO events (conversation_id, kind, detail) VALUES (%s, %s, %s)",
        conversation_id, kind, detail,
    )


@contextmanager
def parcel_lock(tenant_id, awb):
    """Only one thing happens to a parcel at a time. Postgres frees the lock if we crash."""
    with _locks.connection() as connection:
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"{tenant_id}:{awb}",)
        )
        yield
