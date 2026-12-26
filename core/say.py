"""Write figures and dates the way the client's language does."""

from datetime import date, datetime

_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_FI = [
    "maanantaina",
    "tiistaina",
    "keskiviikkona",
    "torstaina",
    "perjantaina",
    "lauantaina",
    "sunnuntaina",
]


def money(value, fi=False):
    text = f"{value:,.0f}"
    return f"{text.replace(',', ' ')} €" if fi else f"€{text}"


def asset(name, fi=False):
    """Fund names stay as they are. Only cash has a translation."""
    return "Käteisvarat" if fi and name == "Cash" else name


def pct(value, fi=False):
    return f"{value:g}".replace(".", ",") + " %" if fi else f"{value:g}%"


def day(d, fi=False):
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{d.day}.{d.month}.{d.year}" if fi else f"{d.day} {d:%B} {d.year}"


def when(moment, fi=False):
    m = datetime.fromisoformat(moment) if isinstance(moment, str) else moment
    if fi:
        return f"{_FI[m.weekday()]} {m.day}.{m.month}. klo {m.hour}.{m.minute:02d}"
    return f"{_EN[m.weekday()]} {m.day} {m:%B}, {m:%H:%M}"
