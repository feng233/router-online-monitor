"""SQLite persistence for routers, clients and online sessions."""

from __future__ import annotations

import os
import re
import sqlite3
import time
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))


def db_path() -> Path:
    return Path(os.environ.get("DB_PATH", data_dir() / "monitor.db"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS routers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    kind         TEXT    NOT NULL DEFAULT 'demo',
    url          TEXT    NOT NULL DEFAULT '',
    username     TEXT    NOT NULL DEFAULT '',
    password     TEXT    NOT NULL DEFAULT '',
    token        TEXT    NOT NULL DEFAULT '',
    interval_sec INTEGER NOT NULL DEFAULT 30,
    enabled      INTEGER NOT NULL DEFAULT 1,
    created_at   INTEGER NOT NULL,
    last_poll_at INTEGER,
    last_ok_at   INTEGER,
    last_error   TEXT
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    router_id   INTEGER NOT NULL REFERENCES routers(id) ON DELETE CASCADE,
    mac         TEXT    NOT NULL,
    ip          TEXT    NOT NULL DEFAULT '',
    hostname    TEXT    NOT NULL DEFAULT '',
    custom_name TEXT    NOT NULL DEFAULT '',
    hidden      INTEGER NOT NULL DEFAULT 0,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    connection_type TEXT NOT NULL DEFAULT '',
    band        TEXT    NOT NULL DEFAULT '',
    ssid        TEXT    NOT NULL DEFAULT '',
    channel     TEXT    NOT NULL DEFAULT '',
    signal      INTEGER,
    rx_rate     REAL,
    tx_rate     REAL,
    first_seen  INTEGER NOT NULL,
    last_seen   INTEGER NOT NULL,
    UNIQUE (router_id, mac)
);

CREATE TABLE IF NOT EXISTS sessions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    start_ts  INTEGER NOT NULL,
    end_ts    INTEGER,
    last_ts   INTEGER NOT NULL,
    open      INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_sessions_client ON sessions (client_id, start_ts);
CREATE INDEX IF NOT EXISTS idx_sessions_open ON sessions (open, last_ts);
CREATE INDEX IF NOT EXISTS idx_clients_router ON clients (router_id);
"""


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(clients)")}
        additions = {
            "sort_order": "INTEGER NOT NULL DEFAULT 0",
            "connection_type": "TEXT NOT NULL DEFAULT ''",
            "band": "TEXT NOT NULL DEFAULT ''",
            "ssid": "TEXT NOT NULL DEFAULT ''",
            "channel": "TEXT NOT NULL DEFAULT ''",
            "signal": "INTEGER",
            "rx_rate": "REAL",
            "tx_rate": "REAL",
        }
        for name, ddl in additions.items():
            if name not in columns:
                conn.execute(f"ALTER TABLE clients ADD COLUMN {name} {ddl}")
        conn.execute("UPDATE clients SET sort_order = id WHERE sort_order = 0")
        conn.execute("PRAGMA user_version = 3")
        conn.commit()
    finally:
        conn.close()


def public_router(row: sqlite3.Row | dict) -> dict:
    """Router fields that are safe to expose to the browser."""
    data = dict(row)
    return {
        "id": data["id"],
        "name": data["name"],
        "kind": data["kind"],
        "url": data.get("url", ""),
        "username": data.get("username", ""),
        "intervalSec": data.get("interval_sec", 30),
        "enabled": bool(data.get("enabled", 1)),
        "createdAt": data.get("created_at"),
        "lastPollAt": data.get("last_poll_at"),
        "lastOkAt": data.get("last_ok_at"),
        "lastError": data.get("last_error"),
        "hasPassword": bool(data.get("password")),
        "hasToken": bool(data.get("token")),
    }


def list_routers() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM routers ORDER BY id").fetchall()
        return [public_router(r) for r in rows]
    finally:
        conn.close()


def get_router_raw(router_id: int) -> dict | None:
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM routers WHERE id = ?", (router_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def purge_old_sessions(days: int) -> int:
    if days <= 0:
        return 0
    cutoff = int(time.time()) - days * 86400
    conn = connect()
    try:
        cur = conn.execute("DELETE FROM sessions WHERE open = 0 AND COALESCE(end_ts, last_ts) < ?", (cutoff,))
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


def backup_bytes(router_id: int | None = None) -> bytes:
    """Return a consistent SQLite snapshot.

    When router_id is provided the snapshot contains only that router, its
    clients and their sessions, while keeping the normal three-table schema.
    """
    target = db_path().parent / f".backup-{os.getpid()}-{int(time.time())}.db"
    source = connect()
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    try:
        if router_id is not None:
            scoped = sqlite3.connect(target)
            scoped.row_factory = sqlite3.Row
            try:
                if not scoped.execute(
                    "SELECT 1 FROM routers WHERE id = ?", (int(router_id),)
                ).fetchone():
                    raise ValueError("路由器不存在")
                scoped.execute("PRAGMA foreign_keys = ON")
                scoped.execute("BEGIN IMMEDIATE")
                scoped.execute(
                    "DELETE FROM sessions WHERE client_id NOT IN "
                    "(SELECT id FROM clients WHERE router_id = ?)",
                    (int(router_id),),
                )
                scoped.execute("DELETE FROM clients WHERE router_id <> ?", (int(router_id),))
                scoped.execute("DELETE FROM routers WHERE id <> ?", (int(router_id),))
                scoped.commit()
            finally:
                scoped.close()
        return target.read_bytes()
    finally:
        target.unlink(missing_ok=True)
        for suffix in ("-wal", "-shm"):
            (target.parent / (target.name + suffix)).unlink(missing_ok=True)


def backups_dir() -> Path:
    return db_path().parent / "backups"


def create_auto_backup() -> tuple[str, int]:
    directory = backups_dir()
    directory.mkdir(parents=True, exist_ok=True)
    name = f"auto-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.db"
    payload = backup_bytes()
    (directory / name).write_bytes(payload)
    old = sorted(directory.glob("auto-*.db"), key=lambda path: path.stat().st_mtime)
    for path in old[:-20]:
        path.unlink(missing_ok=True)
    return name, len(payload)


def backup_file(name: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9._-]+\.db", name or "") or ".." in name:
        raise ValueError("备份文件名无效")
    path = (backups_dir() / name).resolve()
    root = backups_dir().resolve()
    if path.parent != root or not path.is_file():
        raise ValueError("备份不存在")
    return path.read_bytes()


def reset_database() -> tuple[str, int]:
    """Create an automatic backup, then remove all routers/clients/sessions."""
    name, size = create_auto_backup()
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM clients")
        conn.execute("DELETE FROM routers")
        conn.execute(
            "DELETE FROM sqlite_sequence WHERE name IN ('routers', 'clients', 'sessions')"
        )
        conn.commit()
        return name, size
    finally:
        conn.close()


def restore_from_bytes(data: bytes) -> dict:
    """Validate an uploaded SQLite file and replace all local records."""
    if not data.startswith(b"SQLite format 3\x00"):
        raise ValueError("文件不是有效的 SQLite 数据库")
    target = db_path().parent / f".restore-{os.getpid()}-{int(time.time())}.db"
    target.write_bytes(data)
    backup = sqlite3.connect(target)
    backup.row_factory = sqlite3.Row
    try:
        expected = {"routers", "clients", "sessions"}
        tables = {
            row["name"] for row in backup.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        if not expected.issubset(tables):
            raise ValueError("备份缺少 routers / clients / sessions 表")
        conn = connect()
        try:
            for table in expected:
                current_columns = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]
                backup_columns = [row["name"] for row in backup.execute(f"PRAGMA table_info({table})")]
                if current_columns != backup_columns:
                    raise ValueError(f"备份版本不兼容（{table} 字段不一致）")
            counts = {
                table: backup.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in expected
            }
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM clients")
            conn.execute("DELETE FROM routers")
            conn.execute("ATTACH DATABASE ? AS incoming", (str(target),))
            for table in ("routers", "clients", "sessions"):
                conn.execute(f"INSERT INTO {table} SELECT * FROM incoming.{table}")
            conn.commit()
            return counts
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    finally:
        backup.close()
        target.unlink(missing_ok=True)
        for suffix in ("-wal", "-shm"):
            (target.parent / (target.name + suffix)).unlink(missing_ok=True)

