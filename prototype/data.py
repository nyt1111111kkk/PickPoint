"""Учебные данные. Все хозяйства и сеансы вымышлены."""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB = Path(__file__).with_name("demo.sqlite3")
VISITORS = ("Гость 1", "Гость 2", "Гость 3")


def connect(path=DB):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS farms (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, region TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY, farm INTEGER NOT NULL REFERENCES farms(id),
            crop TEXT NOT NULL, price INTEGER NOT NULL, starts TEXT NOT NULL,
            capacity INTEGER NOT NULL, group_limit INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY, visitor TEXT NOT NULL,
            slot INTEGER NOT NULL REFERENCES slots(id),
            adults INTEGER NOT NULL CHECK(adults >= 1),
            children INTEGER NOT NULL CHECK(children >= 0),
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','confirmed','rejected','cancelled')),
            number TEXT UNIQUE, reason TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS active_booking
            ON bookings(visitor, slot) WHERE status IN ('pending','confirmed');
    """)
    if not db.execute("SELECT 1 FROM farms").fetchone():
        # Ближайший летний сезон, чтобы демонстрация работала и зимой.
        now = datetime.now()
        start = max(datetime(now.year, 6, 20), now + timedelta(days=1))
        if start.month > 8:
            start = datetime(now.year + 1, 6, 20)
        day = start.date().isoformat()
        with db:
            db.executemany("INSERT INTO farms VALUES (?, ?, ?)", [
                (1, "Ягодная долина", "Дмитров"), (2, "Солнечный сад", "Коломна"),
                (3, "Зелёная грядка", "Истра")])
            db.executemany("INSERT INTO slots VALUES (?, ?, ?, ?, ?, ?, ?)", [
                (1, 1, "Клубника", 450, day+" 09:00", 5, 4),
                (2, 1, "Клубника", 450, day+" 14:00", 12, 6),
                (3, 2, "Черешня", 550, day+" 10:00", 8, 5),
                (4, 3, "Огурцы", 120, day+" 11:00", 15, 8)])
    return db
