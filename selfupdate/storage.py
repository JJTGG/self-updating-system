"""Transactional state backend and the minimal publication protocol."""
import json
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path
from typing import Protocol
from .errors import UpdateError
from .state import digest

class StateBackend(Protocol):
    def publish(self, content: bytes) -> bool: ...

class SQLiteState:
    """Single local database with transactional publication and bounded history."""
    def __init__(self, path: str | Path, retention: int = 20):
        if type(retention) is not int or not 2 <= retention <= 1000:
            raise UpdateError("invalid_retention")
        self.path = Path(path)
        self.retention = retention

    @contextmanager
    def _transaction(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=5)) as db:
                db.execute("PRAGMA foreign_keys = ON")
                db.execute("BEGIN IMMEDIATE")
                try:
                    db.execute("CREATE TABLE IF NOT EXISTS snapshots (hash TEXT PRIMARY KEY, payload BLOB NOT NULL, sequence INTEGER NOT NULL)")
                    db.execute("CREATE TABLE IF NOT EXISTS current_state (id INTEGER PRIMARY KEY CHECK(id=1), hash TEXT NOT NULL REFERENCES snapshots(hash))")
                    yield db
                    db.commit()
                except BaseException:
                    db.rollback()
                    raise
        except (sqlite3.Error, OSError):
            raise UpdateError("sqlite_state_error") from None

    @staticmethod
    def _checked(row):
        if row is None:
            return None
        key, content = row
        if not isinstance(content, bytes) or digest(content) != key:
            raise UpdateError("snapshot_corrupt")
        return content

    def _publish(self, db, content: bytes) -> bool:
        key = digest(content)
        row = db.execute("SELECT s.hash,s.payload FROM current_state c JOIN snapshots s ON s.hash=c.hash WHERE c.id=1").fetchone()
        previous = self._checked(row)
        if previous == content:
            return False
        # Existing snapshots are checked before reuse; never overwrite corruption.
        self._checked(db.execute("SELECT hash,payload FROM snapshots WHERE hash=?", (key,)).fetchone())
        sequence = db.execute("SELECT COALESCE(MAX(sequence),0)+1 FROM snapshots").fetchone()[0]
        db.execute("INSERT INTO snapshots(hash,payload,sequence) VALUES(?,?,?) ON CONFLICT(hash) DO UPDATE SET sequence=excluded.sequence", (key, content, sequence))
        db.execute("INSERT INTO current_state(id,hash) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET hash=excluded.hash", (key,))
        db.execute("DELETE FROM snapshots WHERE hash NOT IN (SELECT hash FROM snapshots ORDER BY sequence DESC LIMIT ?)", (self.retention,))
        return True

    def publish(self, content: bytes) -> bool:
        with self._transaction() as db:
            return self._publish(db, content)

    def latest_bytes(self) -> bytes | None:
        with self._transaction() as db:
            return self._checked(db.execute("SELECT s.hash,s.payload FROM current_state c JOIN snapshots s ON s.hash=c.hash WHERE c.id=1").fetchone())

    def restore(self, snapshot_hash: str, validate) -> bool:
        if len(snapshot_hash) != 64 or any(c not in "0123456789abcdef" for c in snapshot_hash):
            raise UpdateError("invalid_snapshot")
        with self._transaction() as db:
            content = self._checked(db.execute("SELECT hash,payload FROM snapshots WHERE hash=?", (snapshot_hash,)).fetchone())
            if content is None:
                raise UpdateError("snapshot_unavailable")
            try:
                payload = json.loads(content)
            except (ValueError, UnicodeError):
                raise UpdateError("snapshot_corrupt") from None
            validate(payload)
            return self._publish(db, content)
