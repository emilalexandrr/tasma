"""Create the fictional clients and their two sets of records."""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.paths import DB  # noqa: E402

# Raise this when a table changes: an older database is then rebuilt at start.
VERSION = 3
TABLES = {
    "crm_profiles": "client_id TEXT PRIMARY KEY, client_name TEXT, segment TEXT, rm_name TEXT, rm_email TEXT, risk_profile TEXT, special_notes TEXT",
    "core_pms": "client_id TEXT, asset_id TEXT, asset_name TEXT, asset_class TEXT, market_value_eur REAL, weight_pct REAL, last_updated TEXT",
    "ods_reporting": "client_id TEXT, asset_id TEXT, asset_name TEXT, asset_class TEXT, reported_value_eur REAL, weight_pct REAL, report_date TEXT",
    "movements": "client_id TEXT, asset_id TEXT, posted TEXT, kind TEXT, amount_eur REAL",
    "commitments": "client_id TEXT, asset_id TEXT, committed_eur REAL",
    "client_care": "client_id TEXT PRIMARY KEY, contact TEXT, city TEXT, area TEXT, likes TEXT, likes_why TEXT, times TEXT, hosting INTEGER, guests INTEGER",
    "free_slots": "advisor TEXT, weekday INTEGER, at TEXT",
    "reviews": "id INTEGER PRIMARY KEY, created TEXT, client_id TEXT, client_name TEXT, advisor TEXT, severity TEXT, question TEXT, reason TEXT, kind TEXT, topic TEXT, stage TEXT, due TEXT, asked TEXT, result TEXT, closed TEXT, note TEXT",
    "bookings": "review_id INTEGER PRIMARY KEY, advisor TEXT, start TEXT, minutes INTEGER, format TEXT, place TEXT, guests INTEGER, status TEXT, reference TEXT, UNIQUE(advisor, start)",
}


def is_current():
    if not DB.exists():
        return False
    c = sqlite3.connect(DB)
    version = c.execute("PRAGMA user_version").fetchone()[0]
    c.close()
    return version == VERSION


def seed():
    c = sqlite3.connect(DB)
    c.executescript("".join(f"DROP TABLE IF EXISTS {t};" for t in TABLES))
    for name, columns in TABLES.items():
        c.execute(f"CREATE TABLE {name}({columns})")
    c.execute(f"PRAGMA user_version={VERSION}")
    clients = [
        (
            "CL-1001",
            "Lindholm Family Office",
            "Family Office",
            "Anna Virtanen",
            "anna@example.test",
            "Balanced",
            "",
        ),
        (
            "CL-1002",
            "Kallio Foundation",
            "Foundation",
            "Mika Laine",
            "mika@example.test",
            "Balanced",
            "An updated valuation of the infrastructure fund was posted on 18 December.",
        ),
        (
            "CL-1003",
            "Söderström Holding Oy",
            "Private Banking",
            "Erik Holm",
            "erik@example.test",
            "Growth",
            "Ownership passes to the next generation in 2027. The board follows news on its holdings closely.",
        ),
    ]
    c.executemany("INSERT INTO crm_profiles VALUES(?,?,?,?,?,?,?)", clients)
    sets = {
        "CL-1001": [
            ("cash", "Cash", "Cash", 540000, 12),
            ("bond", "Aava Credit Fund", "Fixed Income", 1710000, 38),
            ("equity", "Vireo Equity Select", "Equity", 1125000, 25),
            ("infra", "Väylä Infrastructure Fund II", "Alternatives", 675000, 15),
            ("timber", "Kelo Timber Fund I", "Alternatives", 450000, 10),
        ],
        "CL-1002": [
            ("cash", "Cash", "Cash", 1020000, 20),
            ("infra", "Väylä Infrastructure Fund II", "Alternatives", 1534200, 30),
            ("equity", "Vireo Equity Select", "Equity", 1530000, 30),
            ("bond", "Aava Credit Fund", "Fixed Income", 1020000, 20),
        ],
        "CL-1003": [
            ("bond", "Aava Credit Fund", "Fixed Income", 3280000, 40),
            ("equity", "Vireo Equity Select", "Equity", 2870000, 35),
            ("pe", "Private Equity Co-Invest", "Alternatives", 1230000, 15),
            ("cash", "Cash", "Cash", 820000, 10),
        ],
    }
    for cid, rows in sets.items():
        for aid, name, cls, val, weight in rows:
            c.execute(
                "INSERT INTO core_pms VALUES(?,?,?,?,?,?,?)",
                (cid, aid, name, cls, val, weight, "2026-12-18"),
            )
            ods = val - 14200 if cid == "CL-1002" and aid == "infra" else val
            c.execute(
                "INSERT INTO ods_reporting VALUES(?,?,?,?,?,?,?)",
                (
                    cid,
                    aid,
                    name,
                    cls,
                    ods,
                    weight,
                    "2026-12-17" if cid == "CL-1002" else "2026-12-18",
                ),
            )
    c.execute(
        "INSERT INTO movements VALUES('CL-1002','infra','2026-12-18','Valuation update',14200)"
    )
    c.executemany(
        "INSERT INTO commitments VALUES(?,'infra',?)",
        [("CL-1001", 800000), ("CL-1002", 1800000)],
    )
    c.executemany(
        "INSERT INTO client_care VALUES(?,?,?,?,?,?,?,?,?)",
        [
            (
                "CL-1001",
                "Helena Lindholm",
                "Espoo",
                "Westend, Espoo",
                "visit",
                "Helena Lindholm prefers to meet in Westend",
                "morning",
                1,
                1,
            ),
            (
                "CL-1002",
                "Pirjo Aho",
                "Tampere",
                "Tampere",
                "video",
                "The board usually meets by video conference",
                "any",
                0,
                2,
            ),
            (
                "CL-1003",
                "Johan Söderström",
                "Helsinki",
                "Kaartinkaupunki, Helsinki",
                "lunch",
                "Johan Söderström prefers to meet over lunch",
                "any",
                1,
                2,
            ),
        ],
    )
    c.executemany(
        "INSERT INTO free_slots VALUES(?,?,?)",
        [
            (name, weekday, at)
            for name, rows in {
                "Anna Virtanen": {0: "09:30", 1: "10:00 14:00", 3: "09:00 12:00"},
                "Mika Laine": {0: "13:00", 2: "10:00", 3: "14:30"},
                "Erik Holm": {0: "09:00", 1: "15:00", 2: "12:00", 3: "09:30 12:00"},
            }.items()
            for weekday, times in rows.items()
            for at in times.split()
        ],
    )
    c.commit()
    c.close()


if __name__ == "__main__":
    seed()
