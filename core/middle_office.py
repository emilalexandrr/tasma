"""Explain a mismatch from posted movements, and close it only if it adds up exactly.

Nobody types a figure here. Either posted movements explain every euro of the gap, and
the reporting copy can be brought up to date, or the case stays open for investigation.
"""

import sqlite3
from contextlib import closing
from decimal import Decimal

from .paths import DB
from .reconciler import reconcile


def explain(client_id):
    rec = reconcile(client_id)
    found, open_items = [], []
    for item in rec["mismatched_assets"]:
        issues = item.get("issues", [])
        plain = len(issues) == 1 and issues[0]["field"] == "market_value_eur"
        with closing(sqlite3.connect(DB)) as c:
            c.row_factory = sqlite3.Row
            rows = [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM movements WHERE client_id=? AND asset_id=? AND posted>? AND posted<=?",
                    (
                        client_id,
                        item["asset_id"],
                        rec["ods_as_of"] or "",
                        rec["core_as_of"],
                    ),
                )
            ]
        total = sum((Decimal(str(r["amount_eur"])) for r in rows), Decimal(0))
        if plain and rows and total == Decimal(str(issues[0]["difference"])):
            found += [{**r, "asset_name": item["asset_name"]} for r in rows]
        else:
            open_items.append(item["asset_name"])
    return {
        "explained": bool(found) and not open_items,
        "movements": found,
        "unexplained": open_items,
        "gap_eur": abs(rec["discrepancy_eur"]),
        "copy_date": rec["ods_as_of"],
        "system_date": rec["core_as_of"],
    }


def bring_up_to_date(client_id):
    """Post the explained movements to the reporting copy and compare again."""
    why = explain(client_id)
    if not why["explained"]:
        raise ValueError("The difference is not fully explained by posted movements")
    with closing(sqlite3.connect(DB)) as c, c:
        for m in why["movements"]:
            c.execute(
                "UPDATE ods_reporting SET reported_value_eur=reported_value_eur+? WHERE client_id=? AND asset_id=?",
                (m["amount_eur"], client_id, m["asset_id"]),
            )
        c.execute(
            "UPDATE ods_reporting SET report_date=? WHERE client_id=?",
            (why["system_date"], client_id),
        )
    return reconcile(client_id)
