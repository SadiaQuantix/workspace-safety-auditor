"""Durable local retry queue for application records."""

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path


class SyncQueue:
    def __init__(self, path, clock=time.time):
        self.path = Path(path)
        self.clock = clock

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("""CREATE TABLE IF NOT EXISTS jobs (
            kind TEXT NOT NULL, item_id TEXT NOT NULL, payload TEXT NOT NULL,
            version INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
            due REAL NOT NULL, lease_until REAL NOT NULL DEFAULT 0, last_error TEXT,
            PRIMARY KEY (kind, item_id))""")
        return connection

    def enqueue(self, kind, item_id, payload):
        with closing(self._connect()) as db, db:
            db.execute("""INSERT INTO jobs(kind,item_id,payload,version,due) VALUES(?,?,?,1,?)
                ON CONFLICT(kind,item_id) DO UPDATE SET payload=excluded.payload,
                version=jobs.version+1, attempts=0, due=excluded.due, last_error=NULL""",
                       (kind, str(item_id), json.dumps(payload), self.clock()))
            return db.execute("SELECT version FROM jobs WHERE kind=? AND item_id=?",
                              (kind, str(item_id))).fetchone()["version"]

    def pending(self):
        with closing(self._connect()) as db, db:
            return [dict(row) for row in db.execute(
                "SELECT kind,item_id,attempts,due,last_error FROM jobs ORDER BY due,kind,item_id")]

    def discard(self, kind, item_id, version=None):
        with closing(self._connect()) as db, db:
            if version is None:
                db.execute("DELETE FROM jobs WHERE kind=? AND item_id=?", (kind, str(item_id)))
            else:
                db.execute("DELETE FROM jobs WHERE kind=? AND item_id=? AND version=?",
                           (kind, str(item_id), version))

    def process(self, handler, limit=20, force=False):
        """Claim each job once per call; retain failures for later retries."""
        completed = failed = 0
        now = self.clock()
        with closing(self._connect()) as db, db:
            jobs = list(db.execute("""SELECT * FROM jobs WHERE lease_until<=? AND (? OR due<=?)
                ORDER BY CASE kind WHEN 'event' THEN 0 WHEN 'alert' THEN 1 ELSE 2 END, due LIMIT ?""",
                                   (now, int(force), now, limit)))
        for job in jobs:
            with closing(self._connect()) as db, db:
                claimed = db.execute("""UPDATE jobs SET lease_until=? WHERE kind=? AND item_id=?
                    AND version=? AND lease_until<=?""",
                    (self.clock() + 120, job["kind"], job["item_id"], job["version"], self.clock())).rowcount
            if not claimed:
                continue
            try:
                handler(job["kind"], job["item_id"], json.loads(job["payload"]))
            except Exception as exc:
                delay = min(3600, 5 * 2 ** min(job["attempts"], 10))
                with closing(self._connect()) as db, db:
                    db.execute("""UPDATE jobs SET attempts=attempts+1,due=?,lease_until=0,last_error=?
                        WHERE kind=? AND item_id=? AND version=?""",
                        (self.clock() + delay, type(exc).__name__, job["kind"], job["item_id"], job["version"]))
                    db.execute("UPDATE jobs SET lease_until=0 WHERE kind=? AND item_id=? AND version<>?",
                               (job["kind"], job["item_id"], job["version"]))
                failed += 1
            else:
                with closing(self._connect()) as db, db:
                    db.execute("DELETE FROM jobs WHERE kind=? AND item_id=? AND version=?",
                               (job["kind"], job["item_id"], job["version"]))
                    db.execute("UPDATE jobs SET lease_until=0 WHERE kind=? AND item_id=? AND version<>?",
                               (job["kind"], job["item_id"], job["version"]))
                completed += 1
        return {"completed": completed, "failed": failed}
