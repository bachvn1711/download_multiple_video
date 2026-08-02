from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
        CREATE TABLE IF NOT EXISTS downloads (id INTEGER PRIMARY KEY, original_url TEXT NOT NULL, resolved_url TEXT NOT NULL, platform TEXT NOT NULL, video_id TEXT NOT NULL, uploader TEXT, title TEXT, upload_date TEXT, output_path TEXT, status TEXT NOT NULL, file_size INTEGER, duration REAL, checksum TEXT, retry_count INTEGER DEFAULT 0, error_message TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, completed_at TEXT, UNIQUE(platform, video_id));
        CREATE TABLE IF NOT EXISTS channel_scans (id INTEGER PRIMARY KEY, channel_url TEXT NOT NULL, platform TEXT NOT NULL, scan_started_at TEXT DEFAULT CURRENT_TIMESTAMP, scan_completed_at TEXT, discovered_count INTEGER DEFAULT 0, error_message TEXT);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        self.connection.commit()

    @staticmethod
    def key(platform: str, video_id: str, url: str) -> tuple[str, str]:
        return platform, video_id or hashlib.sha256(url.encode()).hexdigest()

    def find(self, platform: str, video_id: str) -> sqlite3.Row | None:
        return self.connection.execute("SELECT * FROM downloads WHERE platform=? AND video_id=?", (platform, video_id)).fetchone()

    def upsert(self, values: dict[str, Any]) -> None:
        keys = list(values)
        columns = ",".join(keys)
        placeholders = ",".join("?" for _ in keys)
        updates = ",".join(f"{key}=excluded.{key}" for key in keys if key not in {"platform", "video_id"})
        self.connection.execute(f"INSERT INTO downloads ({columns}) VALUES ({placeholders}) ON CONFLICT(platform,video_id) DO UPDATE SET {updates}", [values[key] for key in keys])
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

