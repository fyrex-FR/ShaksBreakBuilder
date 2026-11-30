"""Stockage des projets de break: un document JSON par projet dans SQLite (un seul utilisateur, quelques projets)."""
import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Store:
    def __init__(self, path: str | None = None):
        path = path or os.environ.get('BUILDER_DB') or str(ROOT / 'data' / 'builder.db')
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute('PRAGMA journal_mode=WAL')
        self._db.execute(
            'CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, doc TEXT NOT NULL, '
            'created_at REAL NOT NULL, updated_at REAL NOT NULL)')
        self._db.commit()

    def list(self):
        with self._lock:
            rows = self._db.execute('SELECT id, name, created_at, updated_at FROM projects ORDER BY updated_at DESC').fetchall()
        return [dict(r) for r in rows]

    def create(self, name: str, doc: dict) -> str:
        pid = uuid.uuid4().hex[:10]
        now = time.time()
        with self._lock:
            self._db.execute('INSERT INTO projects VALUES (?,?,?,?,?)', (pid, name, json.dumps(doc, ensure_ascii=False), now, now))
            self._db.commit()
        return pid

    def get(self, pid: str):
        with self._lock:
            r = self._db.execute('SELECT * FROM projects WHERE id=?', (pid,)).fetchone()
        if not r:
            return None
        return {'id': r['id'], 'name': r['name'], 'doc': json.loads(r['doc']), 'created_at': r['created_at'], 'updated_at': r['updated_at']}

    def save(self, pid: str, doc: dict) -> bool:
        with self._lock:
            cur = self._db.execute('UPDATE projects SET name=?, doc=?, updated_at=? WHERE id=?',
                                   (doc.get('name') or 'Sans nom', json.dumps(doc, ensure_ascii=False), time.time(), pid))
            self._db.commit()
        return cur.rowcount > 0

    def delete(self, pid: str) -> bool:
        with self._lock:
            cur = self._db.execute('DELETE FROM projects WHERE id=?', (pid,))
            self._db.commit()
        return cur.rowcount > 0
