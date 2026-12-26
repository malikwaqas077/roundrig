"""Saved scenarios with versions, and the runs made from them. Each visitor sees only their own."""

import json
import sqlite3
import time
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS scenario(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL, version INTEGER NOT NULL, spec TEXT NOT NULL,
  digest TEXT NOT NULL, model TEXT NOT NULL, note TEXT NOT NULL, made REAL NOT NULL, UNIQUE(owner, name, version));
CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY, owner TEXT NOT NULL, spec TEXT NOT NULL, digest TEXT NOT NULL, model TEXT NOT NULL,
  result TEXT NOT NULL, metrics TEXT NOT NULL, made REAL NOT NULL);
CREATE INDEX IF NOT EXISTS run_owner ON run(owner, id);
"""
KEEP_DAYS, MOST_SCENARIOS, MOST_RUNS = 30, 60, 40


@contextmanager
def db():
    config.VAR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.VAR / "roundrig.db", timeout=20)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        with con:
            yield con
    finally:
        con.close()


def save(owner, name, spec, digest, model, note) -> dict:
    """A new version only when something changed. Old versions are never edited."""
    text = json.dumps(spec, sort_keys=True)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        con.execute("DELETE FROM scenario WHERE made < ?", (time.time() - KEEP_DAYS * 86400,))
        last = con.execute("SELECT * FROM scenario WHERE owner=? AND name=? ORDER BY version DESC LIMIT 1", (owner, name)).fetchone()
        if last and last["digest"] == digest:
            return _row(last) | {"new": False}
        if con.execute("SELECT count(*) FROM scenario WHERE owner=?", (owner,)).fetchone()[0] >= MOST_SCENARIOS:
            raise ValueError("You have reached the limit of saved scenarios for this demo.")
        cur = con.execute("INSERT INTO scenario(owner,name,version,spec,digest,model,note,made) VALUES(?,?,?,?,?,?,?,?)",
                          (owner, name, last["version"] + 1 if last else 1, text, digest, model, note, time.time()))
        return _row(con.execute("SELECT * FROM scenario WHERE id=?", (cur.lastrowid,)).fetchone()) | {"new": True}


def _row(r) -> dict:
    d = dict(r)
    d.pop("owner", None)
    for k in ("spec", "metrics"):
        if k in d:
            d[k] = json.loads(d[k])
    return d


def scenarios(owner) -> list[dict]:
    with db() as con:
        return [_row(r) for r in con.execute("SELECT * FROM scenario WHERE owner=? ORDER BY name, version DESC", (owner,))]


def add_run(owner, spec, digest, model, result, metrics) -> int:
    with db() as con:
        cur = con.execute("INSERT INTO run(owner,spec,digest,model,result,metrics,made) VALUES(?,?,?,?,?,?,?)",
                          (owner, json.dumps(spec), digest, model, result, json.dumps(metrics), time.time()))
        con.execute("DELETE FROM run WHERE owner=? AND id NOT IN (SELECT id FROM run WHERE owner=? ORDER BY id DESC LIMIT ?)", (owner, owner, MOST_RUNS))
        return cur.lastrowid


def runs(owner) -> list[dict]:
    with db() as con:
        return [_row(r) for r in con.execute("SELECT * FROM run WHERE owner=? ORDER BY id DESC", (owner,))]
