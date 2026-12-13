"""Postgres store for what users create: actions, saved views, export records."""
import json
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from .deps import DATABASE_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS actions (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    kind        TEXT NOT NULL,          -- customer | site | zone
    target      TEXT NOT NULL,          -- customer_ref, site_code or zone id
    title       TEXT NOT NULL,
    owner       TEXT,
    detail      JSONB NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'to_validate'
);
CREATE TABLE IF NOT EXISTS exports (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    name        TEXT NOT NULL,
    filters     JSONB NOT NULL DEFAULT '{}',
    row_count   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_views (
    id          SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    name        TEXT NOT NULL,
    state       JSONB NOT NULL
);
"""

STATUS_FLOW = {"to_validate": ["in_progress", "rejected"], "in_progress": ["done"], "done": [], "rejected": []}


@contextmanager
def conn():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True) as c:
        yield c


def init():
    with conn() as c:
        c.execute(SCHEMA)


def ping():
    try:
        with conn() as c:
            c.execute("SELECT 1")
        return True
    except Exception:
        return False


def insert(table, **values):
    cols = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    vals = [json.dumps(v) if isinstance(v, (dict, list)) else v for v in values.values()]
    with conn() as c:
        return c.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks}) RETURNING *", vals).fetchone()


def fetch(sql, params=None):
    with conn() as c:
        return c.execute(sql, params or []).fetchall()
