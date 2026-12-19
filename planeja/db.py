"""Persistência em SQLite. Datas em ISO (YYYY-MM-DD), horários em minutos do dia."""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (
    id            INTEGER PRIMARY KEY,
    name          TEXT    NOT NULL,
    duration_min  INTEGER NOT NULL CHECK (duration_min > 0),
    color         TEXT    NOT NULL DEFAULT '#3584e4',
    archived      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS entry (
    id            INTEGER PRIMARY KEY,
    activity_id   INTEGER NOT NULL REFERENCES activity(id) ON DELETE CASCADE,
    date          TEXT    NOT NULL,
    start_min     INTEGER NOT NULL CHECK (start_min BETWEEN 0 AND 1439),
    duration_min  INTEGER NOT NULL CHECK (duration_min > 0),
    status        TEXT    NOT NULL DEFAULT 'planned'
                          CHECK (status IN ('planned', 'done', 'skipped')),
    origin        TEXT    NOT NULL DEFAULT 'manual'
                          CHECK (origin IN ('manual', 'suggested'))
);

CREATE INDEX IF NOT EXISTS entry_date ON entry(date);

CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""

DEFAULT_ACTIVITIES = [
    ("Cozinhar", 60, "#f2542d"),
    ("Limpar a casa", 90, "#0f9d94"),
    ("Lavar banheiro", 40, "#3b6cf6"),
    ("Lavar roupa", 30, "#9b5de5"),
    ("Mercado", 60, "#2fa84f"),
    ("Exercício", 45, "#e83f8b"),
]

# Paleta da identidade v1 → v3. Só troca cores que o usuário não personalizou.
PALETTE_V3 = {
    "#e66100": "#f2542d",
    "#2190a4": "#0f9d94",
    "#3584e4": "#3b6cf6",
    "#9141ac": "#9b5de5",
    "#26a269": "#2fa84f",
    "#c01c28": "#e83f8b",
}


@dataclass
class Activity:
    id: int
    name: str
    duration_min: int
    color: str
    archived: bool = False


@dataclass
class Entry:
    id: int
    activity_id: int
    date: dt.date
    start_min: int
    duration_min: int
    status: str = "planned"
    origin: str = "manual"

    @property
    def end_min(self) -> int:
        return self.start_min + self.duration_min


def default_db_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"))
    path = base / "planeja" / "planeja.db"
    old = base / "planner" / "planner.db"  # nome antigo do app (v0.1)
    if not path.exists() and old.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        old.rename(path)
    return path


class Database:
    def __init__(self, path: str | Path | None = None, seed: bool = True):
        if path is None:
            path = default_db_path()
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        if seed:
            self._seed_once()
        self._migrate_palette()

    def _migrate_palette(self) -> None:
        if self.conn.execute("SELECT 1 FROM meta WHERE key='palette' AND value='v3'").fetchone():
            return
        with self.conn:
            for old, new in PALETTE_V3.items():
                self.conn.execute("UPDATE activity SET color=? WHERE lower(color)=?", (new, old))
            self.conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('palette', 'v3')")

    def close(self) -> None:
        self.conn.close()

    def _seed_once(self) -> None:
        row = self.conn.execute("SELECT value FROM meta WHERE key='seeded'").fetchone()
        if row:
            return
        with self.conn:
            for name, dur, color in DEFAULT_ACTIVITIES:
                self.conn.execute(
                    "INSERT INTO activity(name, duration_min, color) VALUES (?,?,?)",
                    (name, dur, color),
                )
            self.conn.execute("INSERT INTO meta(key, value) VALUES ('seeded', '1')")

    # ---------- atividades ----------

    def activities(self, include_archived: bool = False) -> list[Activity]:
        sql = "SELECT * FROM activity"
        if not include_archived:
            sql += " WHERE archived = 0"
        sql += " ORDER BY name COLLATE NOCASE"
        return [self._activity(r) for r in self.conn.execute(sql)]

    def activity(self, activity_id: int) -> Activity | None:
        r = self.conn.execute("SELECT * FROM activity WHERE id=?", (activity_id,)).fetchone()
        return self._activity(r) if r else None

    def add_activity(self, name: str, duration_min: int, color: str) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO activity(name, duration_min, color) VALUES (?,?,?)",
                (name.strip(), int(duration_min), color),
            )
        return cur.lastrowid

    def update_activity(self, activity_id: int, name: str, duration_min: int, color: str) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE activity SET name=?, duration_min=?, color=? WHERE id=?",
                (name.strip(), int(duration_min), color, activity_id),
            )

    def delete_activity(self, activity_id: int) -> None:
        """Se a atividade tem histórico, arquiva (para não perder dados); senão apaga."""
        with self.conn:
            used = self.conn.execute(
                "SELECT 1 FROM entry WHERE activity_id=? LIMIT 1", (activity_id,)
            ).fetchone()
            if used:
                self.conn.execute("UPDATE activity SET archived=1 WHERE id=?", (activity_id,))
            else:
                self.conn.execute("DELETE FROM activity WHERE id=?", (activity_id,))

    # ---------- blocos ----------

    def entries_between(self, start: dt.date, end_inclusive: dt.date) -> list[Entry]:
        rows = self.conn.execute(
            "SELECT * FROM entry WHERE date BETWEEN ? AND ? ORDER BY date, start_min",
            (start.isoformat(), end_inclusive.isoformat()),
        )
        return [self._entry(r) for r in rows]

    def add_entry(
        self,
        activity_id: int,
        date: dt.date,
        start_min: int,
        duration_min: int,
        origin: str = "manual",
        status: str = "planned",
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO entry(activity_id, date, start_min, duration_min, status, origin)"
                " VALUES (?,?,?,?,?,?)",
                (activity_id, date.isoformat(), int(start_min), int(duration_min), status, origin),
            )
        return cur.lastrowid

    def update_entry(
        self, entry_id: int, activity_id: int, date: dt.date, start_min: int, duration_min: int
    ) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE entry SET activity_id=?, date=?, start_min=?, duration_min=? WHERE id=?",
                (activity_id, date.isoformat(), int(start_min), int(duration_min), entry_id),
            )

    def set_entry_status(self, entry_id: int, status: str) -> None:
        with self.conn:
            self.conn.execute("UPDATE entry SET status=? WHERE id=?", (status, entry_id))

    def delete_entry(self, entry_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM entry WHERE id=?", (entry_id,))

    # ---------- conversão ----------

    @staticmethod
    def _activity(r: sqlite3.Row) -> Activity:
        return Activity(r["id"], r["name"], r["duration_min"], r["color"], bool(r["archived"]))

    @staticmethod
    def _entry(r: sqlite3.Row) -> Entry:
        return Entry(
            r["id"],
            r["activity_id"],
            dt.date.fromisoformat(r["date"]),
            r["start_min"],
            r["duration_min"],
            r["status"],
            r["origin"],
        )
