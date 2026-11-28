"""storage/sqlite.py：SQLiteStore 通用 KV 表封装。

表结构（架构文档 6.2 节）：
    user_facts(key TEXT PRIMARY KEY, value TEXT)
带线程锁，供 LongTermMemory 等持久化层复用。
"""
from __future__ import annotations

import sqlite3
import threading
from typing import Optional


class SQLiteStore:
    """通用键值存储，基于 SQLite 的 user_facts 表。"""

    def __init__(self, db_path: str) -> None:
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS user_facts "
            "(key TEXT PRIMARY KEY, value TEXT)"
        )
        self._conn.commit()

    def set(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO user_facts(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )
            self._conn.commit()

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            cur = self._conn.execute(
                "SELECT value FROM user_facts WHERE key = ?", (key,)
            )
            row = cur.fetchone()
            return row[0] if row else None

    def all(self) -> dict:
        with self._lock:
            cur = self._conn.execute("SELECT key, value FROM user_facts")
            return {k: v for k, v in cur.fetchall()}

    def delete(self, key: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM user_facts WHERE key = ?", (key,))
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
