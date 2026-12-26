"""Deterministic, row-level reconciliation. No model is involved in this module."""

import sqlite3
from decimal import Decimal

from .paths import DB

VALUE_TOLERANCE = Decimal("0.01")
WEIGHT_TOLERANCE = Decimal("0.01")


def _d(value):
    return Decimal(str(value if value is not None else 0))


def reconcile(client_id, db_path=DB):
    c = sqlite3.connect(db_path)
    c.row_factory = sqlite3.Row
    core_rows = [
        dict(x)
        for x in c.execute(
            "SELECT asset_id,asset_name,asset_class,market_value_eur,weight_pct,last_updated FROM core_pms WHERE client_id=? ORDER BY asset_id",
            (client_id,),
        )
    ]
    ods_rows = [
        dict(x)
        for x in c.execute(
            "SELECT asset_id,asset_name,asset_class,reported_value_eur,weight_pct,report_date FROM ods_reporting WHERE client_id=? ORDER BY asset_id",
            (client_id,),
        )
    ]
    c.close()
    if not core_rows:
        raise KeyError(client_id)
    # Keep duplicates visible instead of silently overwriting one row in a dictionary.
    core_by = {}
    ods_by = {}
    mism = []
    for side, rows, index in [("core", core_rows, core_by), ("ods", ods_rows, ods_by)]:
        for row in rows:
            aid = row["asset_id"]
            if aid in index:
                mism.append(
                    {
                        "asset_id": aid,
                        "asset_name": row["asset_name"],
                        "issue": f"duplicate_{side}_asset_id",
                    }
                )
            index[aid] = row
    total_core = sum((_d(r["market_value_eur"]) for r in core_rows), Decimal(0))
    total_ods = sum((_d(r["reported_value_eur"]) for r in ods_rows), Decimal(0))
    for aid in sorted(set(core_by) | set(ods_by)):
        x = core_by.get(aid)
        y = ods_by.get(aid)
        if x is None:
            mism.append(
                {
                    "asset_id": aid,
                    "asset_name": y["asset_name"],
                    "issue": "ods_only_asset",
                    "difference_eur": str(_d(y["reported_value_eur"])),
                }
            )
            continue
        if y is None:
            mism.append(
                {
                    "asset_id": aid,
                    "asset_name": x["asset_name"],
                    "issue": "core_only_asset",
                    "difference_eur": str(_d(x["market_value_eur"])),
                }
            )
            continue
        issues = []
        diff = _d(x["market_value_eur"]) - _d(y["reported_value_eur"])
        if abs(diff) > VALUE_TOLERANCE:
            issues.append(
                {
                    "field": "market_value_eur",
                    "core": float(_d(x["market_value_eur"])),
                    "ods": float(_d(y["reported_value_eur"])),
                    "difference": float(diff),
                }
            )
        if x["asset_name"] != y["asset_name"]:
            issues.append(
                {"field": "asset_name", "core": x["asset_name"], "ods": y["asset_name"]}
            )
        if x["asset_class"] != y["asset_class"]:
            issues.append(
                {
                    "field": "asset_class",
                    "core": x["asset_class"],
                    "ods": y["asset_class"],
                }
            )
        wd = _d(x["weight_pct"]) - _d(y["weight_pct"])
        if abs(wd) > WEIGHT_TOLERANCE:
            issues.append(
                {
                    "field": "weight_pct",
                    "core": float(_d(x["weight_pct"])),
                    "ods": float(_d(y["weight_pct"])),
                    "difference": float(wd),
                }
            )
        if issues:
            mism.append(
                {"asset_id": aid, "asset_name": x["asset_name"], "issues": issues}
            )
    weight_core = sum((_d(r["weight_pct"]) for r in core_rows), Decimal(0))
    weight_ods = sum((_d(r["weight_pct"]) for r in ods_rows), Decimal(0))
    if (
        abs(weight_core - Decimal(100)) > WEIGHT_TOLERANCE
        or abs(weight_ods - Decimal(100)) > WEIGHT_TOLERANCE
    ):
        mism.append(
            {
                "asset_id": "__portfolio__",
                "asset_name": "Portfolio weight total",
                "issue": "weights_do_not_sum_to_100_percent",
                "core_weight_pct": float(weight_core),
                "ods_weight_pct": float(weight_ods),
            }
        )
    diff_total = total_core - total_ods
    return {
        "is_reconciled": abs(diff_total) <= VALUE_TOLERANCE and not mism,
        "total_core_eur": float(total_core),
        "total_ods_eur": float(total_ods),
        "discrepancy_eur": float(diff_total),
        "core_weight_pct": float(weight_core),
        "ods_weight_pct": float(weight_ods),
        "mismatched_assets": mism,
        "holdings": core_rows,
        "reported": ods_rows,
        "core_as_of": max(r["last_updated"] for r in core_rows),
        "ods_as_of": max((r["report_date"] for r in ods_rows), default=None),
    }
