"""Cases waiting for a person, and the only steps they may take.

advisor -> assistant -> booked     a conversation, booked by the assistant
advisor -> booked                  a conversation in a room or by video, booked at once
middle  -> answered                two records brought into agreement, then answered
any open stage -> closed           closed by hand, with a note
"""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from .paths import DB

OPEN = ("advisor", "assistant", "middle")


class Conflict(Exception):
    """The case has already moved on, or the time was taken."""


def _open():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def _now():
    return datetime.now(timezone.utc).isoformat()


def add(profile, severity, question, reason, kind, topic, due, stage=None):
    stage = stage or ("middle" if kind == "records" else "advisor")
    with closing(_open()) as c, c:
        return c.execute(
            "INSERT INTO reviews(created,client_id,client_name,advisor,severity,question,"
            "reason,kind,topic,stage,due) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                _now(),
                profile["client_id"],
                profile["client_name"],
                profile["rm_name"],
                severity,
                question,
                reason,
                kind,
                topic,
                stage,
                due,
            ),
        ).lastrowid


def get(review_id):
    with closing(_open()) as c:
        row = c.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
        return dict(row) if row else None


def waiting():
    with closing(_open()) as c:
        return [
            dict(r)
            for r in c.execute(
                "SELECT id,created,client_id,client_name,advisor,severity,question,reason,"
                "kind,stage,due FROM reviews WHERE closed IS NULL ORDER BY id DESC"
            )
        ]


def about(client_id, headline, issuer):
    """The newest case for this client on this news: ours, or the client's own question."""
    with closing(_open()) as c:
        rows = c.execute(
            "SELECT id,kind,stage,question,result FROM reviews WHERE client_id=? "
            "AND stage NOT IN ('closed','answered') ORDER BY id DESC",
            (client_id,),
        ).fetchall()
    for r in rows:
        inner = (json.loads(r["result"] or "{}").get("picture") or {}).get("inner")
        ours = r["kind"] == "outreach" and r["question"] == headline
        if ours or (r["kind"] == "meeting" and inner and inner["name"] == issuer):
            return {"id": r["id"], "stage": r["stage"], "asked": not ours}
    return None


def save_result(review_id, result):
    with closing(_open()) as c, c:
        c.execute(
            "UPDATE reviews SET result=? WHERE id=?",
            (json.dumps(result, ensure_ascii=False), review_id),
        )


def set_preference(review_id, fmt):
    with closing(_open()) as c, c:
        n = c.execute(
            "UPDATE reviews SET asked=? WHERE id=? AND stage='advisor' AND kind='meeting'",
            (fmt, review_id),
        ).rowcount
    if not n:
        raise Conflict("This case has already been updated")


def hold(review_id, advisor, option):
    """Reserve the time. The database itself refuses two bookings for one time."""
    direct = option["books"] == "direct"
    stage = "booked" if direct else "assistant"
    reference = f"T-{review_id:04d}" if direct else None
    try:
        with closing(_open()) as c, c:
            n = c.execute(
                "UPDATE reviews SET stage=?, closed=?, note=? WHERE id=? AND stage='advisor' AND closed IS NULL",
                (
                    stage,
                    _now() if direct else None,
                    "Meeting confirmed" if direct else None,
                    review_id,
                ),
            ).rowcount
            if not n:
                raise Conflict("This case has already been updated")
            c.execute(
                "INSERT INTO bookings(review_id,advisor,start,minutes,format,place,guests,"
                "status,reference) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    review_id,
                    advisor,
                    option["start"],
                    option["minutes"],
                    option["format"],
                    option["place"],
                    option["guests"],
                    "booked" if direct else "requested",
                    reference,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise Conflict("This time is no longer available") from exc
    return stage


def booking(review_id):
    with closing(_open()) as c:
        row = c.execute(
            "SELECT * FROM bookings WHERE review_id=?", (review_id,)
        ).fetchone()
        return dict(row) if row else None


def confirm(review_id, reference):
    with closing(_open()) as c, c:
        n = c.execute(
            "UPDATE reviews SET stage='booked', closed=?, note='Meeting confirmed' WHERE id=? AND stage='assistant' AND closed IS NULL",
            (_now(), review_id),
        ).rowcount
        if not n:
            raise Conflict("This case has already been updated")
        c.execute(
            "UPDATE bookings SET status='booked', reference=? WHERE review_id=?",
            (reference, review_id),
        )


def answered(review_id):
    with closing(_open()) as c, c:
        c.execute(
            "UPDATE reviews SET stage='answered', closed=?, note='Reconciled' WHERE id=? AND closed IS NULL",
            (_now(), review_id),
        )


def close(review_id, note):
    """Close one case by hand. Returns the row, or None if it is not waiting."""
    with closing(_open()) as c, c:
        row = c.execute(
            "SELECT * FROM reviews WHERE id=? AND closed IS NULL", (review_id,)
        ).fetchone()
        if row is None:
            return None
        c.execute(
            "UPDATE reviews SET closed=?, note=?, stage='closed' WHERE id=?",
            (_now(), note, review_id),
        )
        c.execute("DELETE FROM bookings WHERE review_id=?", (review_id,))
        return dict(row)
