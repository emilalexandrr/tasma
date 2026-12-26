"""Suggest where and when to meet. Plain rules, and every suggestion says why."""

import os
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timedelta

from .paths import DB
from .say import when

# format -> minutes, working days of notice, who books it
FORMATS = {
    "lunch": (90, 3, "assistant"),
    "office": (60, 2, "direct"),
    "visit": (60, 2, "direct"),
    "video": (30, 1, "direct"),
    "phone": (15, 1, "direct"),
}
NAMES = {
    "lunch": ("Lunch", "Lounas"),
    "office": ("Our office", "Toimistollamme"),
    "visit": ("Your office", "Toimistollanne"),
    "video": ("Video call", "Videotapaaminen"),
    "phone": ("Phone call", "Puhelu"),
}


def today():
    fixed = os.environ.get("TASMA_TODAY")
    return date.fromisoformat(fixed) if fixed else date.today()


def holidays(year):
    """Finnish public holidays and eves that fall on working days."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    n = h + k - 7 * m + 114
    easter = date(year, n // 31, n % 31 + 1)
    midsummer = date(year, 6, 19)
    midsummer += timedelta((4 - midsummer.weekday()) % 7)
    fixed = [(1, 1), (1, 6), (5, 1), (12, 6), (12, 24), (12, 25), (12, 26)]
    return {date(year, *d) for d in fixed} | {
        easter - timedelta(2),
        easter + timedelta(1),
        easter + timedelta(39),
        midsummer,
    }


def working_day(d):
    return d.weekday() < 5 and d not in holidays(d.year)


def add_working_days(d, n):
    while n:
        d += timedelta(1)
        n -= working_day(d)
    return d


def reply_by(start=None):
    """The promise to the client: an answer by 16:00 on the next working day."""
    return datetime.combine(add_working_days(start or today(), 1), time(16))


def care(client_id):
    with closing(sqlite3.connect(DB)) as c:
        c.row_factory = sqlite3.Row
        return dict(
            c.execute(
                "SELECT * FROM client_care WHERE client_id=?", (client_id,)
            ).fetchone()
        )


def allowed(who):
    """Formats that are possible and proper for this client, their favourite first."""
    near = who["city"] in ("Helsinki", "Espoo", "Vantaa", "Kauniainen")
    out = [who["likes"], "office", "visit", "video", "phone"]
    if not near:
        out = [f for f in out if f != "office"]
    # House policy: no hospitality for foundations. Meals only within the capital region.
    if who["hosting"] and near:
        out.append("lunch")
    else:
        out = [f for f in out if f != "lunch"]
    return list(dict.fromkeys(out))


def _place(fmt, who):
    if fmt == "lunch":
        return "Savoy, Eteläesplanadi 14, Helsinki"
    if fmt == "office":
        return "Meeting room 1, our Helsinki office"
    if fmt == "visit":
        return f"{who['client_name']}, {who['area']}"
    return "Video conference" if fmt == "video" else "By telephone"


def _why(fmt, who, topic, asked, light):
    out = []
    if asked:
        out.append("Requested by the client")
    elif fmt == who["likes"]:
        out.append(who["likes_why"])
    if fmt == "lunch":
        out.append(f"Near the client in {who['area']}")
        out.append("Private room, as portfolio matters will be discussed")
    elif fmt == "phone" and topic == "outreach":
        out.append("Reaches the client promptly, ahead of further coverage")
    elif fmt == "phone" and topic == "worry":
        out.append(
            "The client has seen the news. A brief call may be appropriate first"
        )
    elif fmt == "phone" and light:
        out.append("A brief call is sufficient for this enquiry")
    elif fmt == "video" and who["city"] == "Tampere":
        out.append("No travel required between Tampere and Helsinki")
    elif fmt == "visit":
        out.append("No travel required of the client")
    elif fmt == "office" and fmt != who["likes"]:
        out.append("Private meeting room, available for immediate booking")
    if not who["hosting"] and fmt != "phone":
        out.append("No hospitality offered, in line with house policy for foundations")
    return out


def _first_free(fmt, who, slots, taken):
    minutes, notice, _ = FORMATS[fmt]
    d = add_working_days(today(), notice)
    for _ in range(60):
        # Restaurants keep odd hours on New Year's Eve, so no lunch is suggested then.
        if working_day(d) and not (fmt == "lunch" and (d.month, d.day) == (12, 31)):
            for weekday, at in slots:
                noon = at == "12:00"
                if weekday != d.weekday() or noon != (fmt == "lunch"):
                    continue
                if who["times"] == "morning" and not noon and at >= "12:00":
                    continue
                start = f"{d.isoformat()}T{at}"
                if start not in taken:
                    return start, minutes
        d += timedelta(1)
    return None


def options(client, advisor, topic, light=False, asked=None):
    """Up to three suggestions, best first. `light` means a short call is enough."""
    who = {**care(client["client_id"]), "client_name": client["client_name"]}
    order = allowed(who)
    if light or topic == "outreach":
        order = ["phone"] + order
    elif topic == "worry":
        order = order[:1] + ["phone"] + order[1:]
    if asked in order:
        order = [asked] + order
    with closing(sqlite3.connect(DB)) as c:
        slots = c.execute(
            "SELECT weekday, at FROM free_slots WHERE advisor=? ORDER BY weekday, at",
            (advisor,),
        ).fetchall()
        taken = {
            r[0]
            for r in c.execute("SELECT start FROM bookings WHERE advisor=?", (advisor,))
        }
    out = []
    for fmt in dict.fromkeys(order):
        slot = _first_free(fmt, who, slots, taken)
        if slot:
            out.append(
                {
                    "format": fmt,
                    "name": NAMES[fmt][0],
                    "place": _place(fmt, who),
                    "start": slot[0],
                    "when": when(slot[0]),
                    "minutes": slot[1],
                    "guests": who["guests"] + 1,
                    "why": _why(fmt, who, topic, fmt == asked, light),
                    "books": FORMATS[fmt][2],
                }
            )
        if len(out) == 3:
            break
    return out


def format_choices(client_id, fi):
    return [
        {"format": f, "name": NAMES[f][1 if fi else 0]}
        for f in allowed(care(client_id))
    ]
