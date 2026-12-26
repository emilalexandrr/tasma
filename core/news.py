"""From a headline to the clients it touches.

`latest` is the only place that knows where news comes from. Today it reads one made-up
headline. A licensed feed would be connected here, and nothing else would change.
"""

import json

from . import handover, planner, reviews
from .audit_logger import append, verify_chain
from .gatekeeper import profiles
from .insight import picture
from .knowledge_base import current
from .paths import ROOT
from .reconciler import reconcile

ASK = {"finnish": False, "assets": [], "facts": ["issuer"]}


def latest():
    return json.loads((ROOT / "data" / "news.json").read_text(encoding="utf-8"))


def _find(news_id):
    item = next((n for n in latest() if n["id"] == news_id), None)
    if item is None:
        raise KeyError(news_id)
    return item


def _holds(rec, issuer):
    """The issuer must match a current fund note exactly. A similar name is not enough."""
    note = current("bond")[0]
    named = bool(note) and note.get("issuer") == issuer
    return named and any(h["asset_id"] == "bond" for h in rec["holdings"])


def affected(item):
    """Clients who hold the issuer, largest confirmed share first."""
    rows = []
    for p in profiles():
        rec = reconcile(p["client_id"])
        if not _holds(rec, item["issuer"]):
            continue
        sure = rec["is_reconciled"]
        inner = picture(p["client_id"], ASK, rec, False)["inner"] if sure else None
        case = reviews.about(p["client_id"], item["headline"], item["issuer"])
        rows.append(
            {
                "client_id": p["client_id"],
                "client_name": p["client_name"],
                "contact": planner.care(p["client_id"])["contact"],
                "advisor": p["rm_name"],
                "eur": inner["eur"] if sure else None,
                "of_all": inner["of_all"] if sure else None,
                "case": case,
            }
        )
    return sorted(rows, key=lambda r: -(r["of_all"] or 0))


def overview():
    return [{**item, "clients": affected(item)} for item in latest()]


def prepare(news_id, client_id):
    """Put the client on their executive's desk. The client is not told anything yet."""
    if not verify_chain():
        raise RuntimeError(
            "The log has been altered and must be reviewed before proceeding"
        )
    item = _find(news_id)
    profile = next((p for p in profiles() if p["client_id"] == client_id), None)
    if profile is None:
        raise KeyError(client_id)
    rec = reconcile(client_id)
    if not _holds(rec, item["issuer"]):
        raise ValueError("This client has no exposure")
    known = reviews.about(client_id, item["headline"], item["issuer"])
    if known:
        case = handover.view(known["id"])
        return {**case.pop("result"), "case": case}

    sure, who, advisor = rec["is_reconciled"], item["issuer"], profile["rm_name"]
    note = current("bond")[0]
    reason = f"{profile['client_name']} is exposed to {who}, which is in the news"
    apart = f"Unreconciled difference of €{abs(rec['discrepancy_eur']):,.0f}"
    result = {
        "decision": "NEWS",
        "why": "news",
        "finnish": False,
        "reason": reason,
        "news": item,
        "words": [],
        "signals": [],
        "response": f"{advisor} would like to discuss {who} with you, following recent news about the company.",
        "picture": picture(client_id, ASK, rec, False),
        "reconciliation": rec,
        "citations": [],
        "replaced": [],
        "brief": {
            "advisor": advisor,
            "client": profile["client_name"],
            "reason": reason,
            "background": profile["special_notes"],
            "holdings": [h for h in rec["holdings"] if h["asset_id"] == "bond"]
            if sure
            else [],
            "total_eur": rec["total_core_eur"] if sure else None,
            "figures_withheld": not sure,
            "notes": [{"text": note["facts"]["issuer"]["en"], "advisor": ""}],
        },
        "trail": [
            {"step": "News", "state": "ok", "finding": f"Names {who}"},
            {
                "step": "Reconciliation",
                "state": "ok" if sure else "stop",
                "finding": f"{len(rec['holdings'])} positions reconciled"
                if sure
                else apart,
            },
            {"step": "Source", "state": "ok", "finding": note["file"]},
            {
                "step": "Decision",
                "state": "skip",
                "finding": f"{advisor} decides"
                if sure
                else "Referred to middle office first",
            },
        ],
    }
    append(client_id, "NEWS", f"{item['id']}: on {advisor}'s desk")
    case_id = reviews.add(
        profile,
        "NEWS",
        item["headline"],
        reason,
        "outreach",
        "outreach",
        planner.reply_by().isoformat(),
        stage="advisor" if sure else "middle",
    )
    reviews.save_result(case_id, result)
    case = handover.view(case_id)
    case.pop("result")
    return {**result, "case": case}
