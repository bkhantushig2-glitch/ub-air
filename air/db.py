"""SQLite persistence: cache the latest reading and log every forecast made.

The forecast log lets the /forecast page show how past predictions compared to
what actually happened.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "ub_air.db"


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fetched_at TEXT NOT NULL,
                payload TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS forecasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                made_at TEXT NOT NULL,
                based_on_time TEXT NOT NULL,
                target_time TEXT NOT NULL,
                predicted_pm25 REAL NOT NULL,
                pm25_at_prediction REAL
            )
        """)


def _now():
    return datetime.now(timezone.utc).isoformat()


def cache_reading(snapshot):
    """Store the latest dashboard snapshot so we can serve it if Open-Meteo is down."""
    with _conn() as conn:
        conn.execute("INSERT INTO readings (fetched_at, payload) VALUES (?, ?)",
                     (_now(), json.dumps(snapshot)))
        # keep only the most recent 200 rows
        conn.execute("""
            DELETE FROM readings WHERE id NOT IN
            (SELECT id FROM readings ORDER BY id DESC LIMIT 200)
        """)


def last_cached_reading():
    """Return the most recent cached snapshot, or None."""
    with _conn() as conn:
        row = conn.execute(
            "SELECT fetched_at, payload FROM readings ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not row:
        return None
    snapshot = json.loads(row["payload"])
    snapshot["_cached_at"] = row["fetched_at"]
    return snapshot


def log_forecast(based_on_time, target_time, predicted_pm25, pm25_now):
    with _conn() as conn:
        conn.execute("""
            INSERT INTO forecasts
            (made_at, based_on_time, target_time, predicted_pm25, pm25_at_prediction)
            VALUES (?, ?, ?, ?, ?)
        """, (_now(), based_on_time, target_time, predicted_pm25, pm25_now))


def recent_forecasts(limit=20):
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM forecasts ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]
