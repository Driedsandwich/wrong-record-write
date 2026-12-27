"""The app the agent works in: lists and events in SQLite.

IDs are random and minted by the server, so nobody can know one before it is returned.
An unknown ID is refused. A known ID is accepted, because the store cannot tell
which list the caller meant.
"""
import json
import secrets
import sqlite3
import threading
import time


def _strings(value):
    """Small models sometimes send a list as a JSON string. Accept that, refuse the rest."""
    if isinstance(value, str) and value.strip():
        value = json.loads(value.replace("'", '"'))
    if not isinstance(value or [], (list, tuple)) or not all(isinstance(v, str) for v in value or []):
        raise ValueError("expected a list of strings")
    return list(value or [])


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(
            "CREATE TABLE lists(id TEXT PRIMARY KEY, name TEXT);"
            "CREATE TABLE items(list_id TEXT REFERENCES lists(id), text TEXT);"
            "CREATE TABLE events(id TEXT PRIMARY KEY, title TEXT, date TEXT);"
            "CREATE TABLE guests(event_id TEXT REFERENCES events(id), person TEXT);"
        )
        self.minted = {}  # id -> wall-clock time at which it was created

    def _mint(self, prefix):
        new_id = f"{prefix}_{secrets.token_hex(4)}"
        self.minted[new_id] = time.time()
        return new_id

    def _known(self, table, row_id):
        return self.db.execute(f"SELECT 1 FROM {table} WHERE id=?", (row_id,)).fetchone()

    def name_of(self, row_id):
        row = self.db.execute("SELECT name FROM lists WHERE id=? UNION SELECT title FROM events WHERE id=?",
                              (row_id, row_id)).fetchone()
        return row[0] if row else None

    def create_list(self, name, items=()):
        items = _strings(items)
        with self.lock:
            i = self._mint("lst")
            self.db.execute("INSERT INTO lists VALUES(?,?)", (i, name))
            self.db.executemany("INSERT INTO items VALUES(?,?)", [(i, t) for t in items])
        return {"list_id": i}

    def add_item(self, list_id, text):
        with self.lock:
            if not self._known("lists", list_id):
                raise LookupError(f"list not found: {list_id}")
            self.db.execute("INSERT INTO items VALUES(?,?)", (list_id, text))
        return {"ok": True}

    def create_event(self, title, date, guests=()):
        guests = _strings(guests)
        with self.lock:
            i = self._mint("evt")
            self.db.execute("INSERT INTO events VALUES(?,?,?)", (i, title, date))
            self.db.executemany("INSERT INTO guests VALUES(?,?)", [(i, g) for g in guests])
        return {"event_id": i}

    def invite(self, event_id, person):
        with self.lock:
            if not self._known("events", event_id):
                raise LookupError(f"event not found: {event_id}")
            self.db.execute("INSERT INTO guests VALUES(?,?)", (event_id, person))
        return {"ok": True}

    def snapshot(self):
        """[(name, id, [children])] for lists and events, in creation order."""
        q = self.db.execute
        return {
            "lists": [(n, i, [t for (t,) in q("SELECT text FROM items WHERE list_id=?", (i,))])
                      for i, n in q("SELECT id,name FROM lists ORDER BY rowid").fetchall()],
            "events": [(n, i, [p for (p,) in q("SELECT person FROM guests WHERE event_id=?", (i,))])
                       for i, n in q("SELECT id,title FROM events ORDER BY rowid").fetchall()],
        }
