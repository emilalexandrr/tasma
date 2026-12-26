"""Dated fund notes. Only the newest note for a fund is ever used."""

import re
from datetime import date

from .paths import NOTES

# Facts that only one fund publishes, so the question need not name the fund.
HOME = {
    "call": "infra",
    "fee": "infra",
    "yield": "bond",
    "issuer": "bond",
    "valuation": "timber",
    "prices": "timber",
}


def documents():
    out = []
    for path in sorted(NOTES.glob("*.md")):
        _, head, body = path.read_text(encoding="utf-8").split("---", 2)
        doc = dict(re.findall(r"^(\w+):\s*(.+)$", head, re.M))
        missing = {"fund", "fund_name", "effective", "quarter"} - set(doc)
        if missing:
            raise ValueError(f"{path.name}: missing {sorted(missing)}")
        date.fromisoformat(doc["effective"])
        doc["file"] = path.name
        doc["facts"] = {}
        for name, block in re.findall(
            r"^## (\w+)\n(.*?)(?=^## |\Z)", body, re.M | re.S
        ):
            doc["facts"][name] = dict(re.findall(r"^(en|fi): (.+)$", block, re.M))
        # Internal guidance is kept apart so it can never reach a client answer.
        doc["advisor"] = doc["facts"].pop("advisor", {}).get("en", "")
        out.append(doc)
    return out


def current(fund):
    """Newest note for one fund, and the older ones it replaces."""
    found = sorted(
        (d for d in documents() if d["fund"] == fund),
        key=lambda d: d["effective"],
        reverse=True,
    )
    return (found[0], found[1:]) if found else (None, [])
