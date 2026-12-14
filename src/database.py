from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import DATA_DIR

DB_PATH = DATA_DIR / "factory.db"


class FactoryDB:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS series (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    genre TEXT NOT NULL,
                    total_parts INTEGER NOT NULL,
                    character_sheet TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    series_id INTEGER NOT NULL,
                    part_number INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL,
                    script_json TEXT NOT NULL,
                    video_path TEXT,
                    status TEXT NOT NULL DEFAULT 'planned',
                    viral_score REAL,
                    curator_reason TEXT,
                    youtube_video_id TEXT,
                    scheduled_publish_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(series_id) REFERENCES series(id),
                    UNIQUE(series_id, part_number)
                );
                """
            )
            # Migración segura si la BD ya existía sin columnas de curación
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(episodes)").fetchall()}
            if "viral_score" not in cols:
                conn.execute("ALTER TABLE episodes ADD COLUMN viral_score REAL")
            if "curator_reason" not in cols:
                conn.execute("ALTER TABLE episodes ADD COLUMN curator_reason TEXT")

    def create_series(
        self, slug: str, title: str, genre: str, total_parts: int, character_sheet: str
    ) -> int:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO series (slug, title, genre, total_parts, character_sheet, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (slug, title, genre, total_parts, character_sheet, now),
            )
            return int(cur.lastrowid)

    def get_used_slugs(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT slug FROM series").fetchall()
            return [r["slug"] for r in rows]

    def get_last_genre(self) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute("SELECT genre FROM series ORDER BY id DESC LIMIT 1").fetchone()
            return row["genre"] if row else None

    def upsert_episode(
        self,
        series_id: int,
        part_number: int,
        title: str,
        description: str,
        hashtags: List[str],
        script_data: Dict[str, Any],
    ) -> int:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO episodes (
                    series_id, part_number, title, description, hashtags_json,
                    script_json, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'scripted', ?, ?)
                ON CONFLICT(series_id, part_number) DO UPDATE SET
                    title=excluded.title,
                    description=excluded.description,
                    hashtags_json=excluded.hashtags_json,
                    script_json=excluded.script_json,
                    updated_at=excluded.updated_at
                """,
                (
                    series_id,
                    part_number,
                    title,
                    description,
                    json.dumps(hashtags, ensure_ascii=False),
                    json.dumps(script_data, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def mark_rendered(self, episode_id: int, video_path: Path) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                "UPDATE episodes SET video_path=?, status='rendered', updated_at=? WHERE id=?",
                (str(video_path), now, episode_id),
            )

    def mark_uploaded(self, episode_id: int, youtube_video_id: str, publish_at: str) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE episodes
                SET youtube_video_id=?, scheduled_publish_at=?, status='scheduled', updated_at=?
                WHERE id=?
                """,
                (youtube_video_id, publish_at, now, episode_id),
            )

    def update_curation_score(self, episode_id: int, score: float, reason: str, archive: bool = False) -> None:
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            if archive:
                conn.execute(
                    "UPDATE episodes SET viral_score=?, curator_reason=?, status='archived', updated_at=? WHERE id=?",
                    (score, reason, now, episode_id),
                )
            else:
                conn.execute(
                    "UPDATE episodes SET viral_score=?, curator_reason=?, updated_at=? WHERE id=?",
                    (score, reason, now, episode_id),
                )

    def list_uploaded_episodes(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT e.*, s.genre, s.total_parts, s.title AS series_title
                FROM episodes e
                JOIN series s ON s.id = e.series_id
                WHERE e.youtube_video_id IS NOT NULL
                ORDER BY e.updated_at DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def list_ready_to_upload(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT e.*, s.genre, s.total_parts, s.title AS series_title
                FROM episodes e
                JOIN series s ON s.id = e.series_id
                WHERE e.status = 'rendered' AND e.video_path IS NOT NULL
                ORDER BY e.series_id ASC, e.part_number ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def list_all_episodes(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT e.id, s.title AS series_title, s.genre, e.part_number, s.total_parts,
                       e.title, e.status, e.video_path, e.youtube_video_id, e.scheduled_publish_at
                FROM episodes e
                JOIN series s ON s.id = e.series_id
                ORDER BY e.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]
