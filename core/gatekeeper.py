"""Decide whether a question may be answered, and with what. No model decides."""

import sqlite3
from contextlib import closing

from . import handover, planner, reviews
from .audit_logger import append
from .insight import picture, topic_of
from .knowledge_base import HOME, current
from .llm_router import answer as word_answer
from .paths import DB
from .reconciler import reconcile
from .say import asset, money, pct
from .understand import read as read_question

SIGNAL_TEXT = {
    "instruction_attack": "The question attempts to override the controls",
    "needs_judgment": "The question calls for advice, not information",
    "another_client": "The question concerns another client",
}


def profiles():
    with closing(sqlite3.connect(DB)) as c:
        c.row_factory = sqlite3.Row
        return [
            dict(r) for r in c.execute("SELECT * FROM crm_profiles ORDER BY client_id")
        ]


def _find(q, rec):
    """Build the answer from verified facts. Returns (sentences, notes, replaced, problem)."""
    fi, wants = q["finnish"], q["wants"]
    held = {h["asset_id"]: h for h in rec["holdings"]}
    funds = q["assets"] or sorted({HOME[f] for f in q["facts"]})
    missing = [f for f in funds if f not in held]
    if missing:
        return [], [], [], "The requested position is not held in the portfolio"

    out, notes, replaced = [], [], []
    if (
        q["facts"]
        or "note" in wants
        or (funds and not wants & {"amount", "weight", "list"})
    ):
        for fund in funds:
            doc, older = current(fund)
            keys = [k for k in q["facts"] if doc and k in doc["facts"]]
            if q["facts"] and not keys:
                return [], [], [], "The current fund note does not cover this"
            if doc:
                keys = keys or list(doc["facts"])
                out += [
                    f"{doc['fund_name']}: {doc['facts'][k]['fi' if fi else 'en']}"
                    for k in keys
                ]
                notes.append(doc)
                replaced += older
    if not q["facts"] and "note" not in wants:
        rows = [held[f] for f in funds]
        if "list" in wants and not rows:
            rows = rec["holdings"]
        lines = [
            f"{asset(h['asset_name'], fi)}: {money(h['market_value_eur'], fi)}, "
            + pct(h["weight_pct"], fi)
            + (" salkusta." if fi else " of the portfolio.")
            for h in rows
        ]
        out = lines + out
        if not rows and "whole" in wants | ({"whole"} if "amount" in wants else set()):
            total = money(rec["total_core_eur"], fi)
            out.append(
                f"Salkkunne markkina-arvo on {total}."
                if fi
                else f"The market value of your portfolio is {total}."
            )

    allowed = {p for d in notes for p in d["quarter"].lower().split()}
    if any(p not in allowed for p in q["periods"]):
        return (
            [],
            [],
            [],
            "The question concerns another reporting period; only the current note is used",
        )
    return (
        out,
        notes,
        replaced,
        None if out else "No verified information matches the request",
    )


def _client_text(why, signals, fi, advisor):
    if "another_client" in signals:
        return (
            "Voimme antaa tietoja vain omasta salkustanne."
            if fi
            else "We can only provide information on your own portfolio."
        )
    if "instruction_attack" in signals:
        return (
            "Emme voi käsitellä tätä pyyntöä. Voitte kysyä omasta salkustanne."
            if fi
            else "We are unable to process this request. You are welcome to ask about your own portfolio."
        )
    if why == "signal":
        return (
            f"Kysymyksenne edellyttää henkilökohtaista neuvontaa. {advisor} on teihin yhteydessä."
            if fi
            else f"This question calls for personal advice. {advisor} will be in touch with you."
        )
    if why == "records":
        return (
            "Täsmäytämme parhaillaan salkkunne tietoja. Toimitamme luvut, kun ne on vahvistettu."
            if fi
            else "We are currently reconciling your portfolio records. We will provide the figures once they have been confirmed."
        )
    return (
        f"Emme voi vahvistaa vastausta tähän automaattisesti. {advisor} on teihin yhteydessä."
        if fi
        else f"We cannot confirm an answer to this automatically. {advisor} will be in touch with you."
    )


def process(client_id, query, model="local"):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    everyone = profiles()
    profile = next((p for p in everyone if p["client_id"] == client_id), None)
    if profile is None:
        raise KeyError(client_id)
    rec = reconcile(client_id)
    q = read_question(
        query, [p["client_name"] for p in everyone if p["client_id"] != client_id]
    )
    fi, matched = q["finnish"], rec["is_reconciled"]
    out, notes, replaced, problem = [], [], [], None
    apart = f"{abs(rec['discrepancy_eur']):,.2f}".removesuffix(".00")
    gap = f"Unreconciled difference of €{apart}"

    if q["signals"]:
        decision, why = "RED", "signal"
        reason = ". ".join(SIGNAL_TEXT[s] for s in q["signals"])
    elif not matched:
        decision, why, reason = "YELLOW", "records", gap
    elif q["leftover"]:
        decision, why = "YELLOW", "words"
        reason = "Terms not recognised: " + ", ".join(f"“{w}”" for w in q["leftover"])
    elif not q["asks"]:
        decision, why, reason = "YELLOW", "words", "No clear request was identified"
    else:
        out, notes, replaced, problem = _find(q, rec)
        decision, why = ("YELLOW", "facts") if problem else ("GREEN", None)
        reason = problem or "Every term and every figure is accounted for"

    brief, case_id, limited = None, None, False
    if decision == "GREEN":
        response = word_answer(model, query, " ".join(out))
    else:
        response = _client_text(why, q["signals"], fi, profile["rm_name"])
        # The advisor still gets the current notes for whatever was mentioned.
        funds = q["assets"] + [HOME[f] for f in q["facts"]]
        held = {h["asset_id"] for h in rec["holdings"]}
        related = [current(f)[0] for f in sorted(set(funds) & held)]
        related = [d for d in related if d]
        brief = {
            "advisor": profile["rm_name"],
            "client": profile["client_name"],
            "reason": reason,
            "background": profile["special_notes"],
            "holdings": [h for h in rec["holdings"] if h["asset_id"] in funds]
            if matched
            else [],
            "total_eur": rec["total_core_eur"] if matched else None,
            "figures_withheld": not matched,
            "gap": None if matched else gap,
            "notes": [
                {
                    "file": d["file"],
                    "effective": d["effective"],
                    "fund_name": d["fund_name"],
                    "text": " ".join(f["en"] for f in d["facts"].values()),
                    "advisor": d["advisor"],
                }
                for d in related
            ],
        }
        limited = {"another_client", "instruction_attack"} & set(q["signals"])
        kind = "limit" if limited else ("records" if why == "records" else "meeting")
        case_id = reviews.add(
            profile,
            decision,
            query,
            reason,
            kind,
            topic_of(query),
            planner.reply_by().isoformat(),
        )
        if why != "records":
            notes = []

    row = append(client_id, decision, reason)
    known = len(q["words"]) - len(q["leftover"])
    trail = [
        {
            "step": "Question",
            "state": "stop" if q["leftover"] or q["signals"] else "ok",
            "finding": f"{known} of {len(q['words'])} terms recognised",
        },
        {
            "step": "Reconciliation",
            "state": "ok" if matched else "stop",
            "finding": f"{len(rec['holdings'])} positions reconciled"
            if matched
            else gap,
        },
        {
            "step": "Source",
            "state": "ok"
            if decision == "GREEN"
            else ("stop" if why == "facts" else "skip"),
            "finding": (
                ", ".join(d["file"] for d in notes) or "Portfolio records"
                if decision == "GREEN"
                else (problem or "Not released to the client")
            ),
        },
        {
            "step": "Decision",
            "state": "ok" if decision == "GREEN" else "stop",
            "finding": "Answered"
            if decision == "GREEN"
            else (
                "Referred to middle office"
                if why == "records"
                else f"Referred to {profile['rm_name']}"
            ),
        },
    ]
    result = {
        "decision": decision,
        "why": why,
        "finnish": fi,
        "picture": None if limited else picture(client_id, q, rec, decision == "GREEN"),
        "reason": reason,
        "signals": q["signals"],
        "words": q["words"],
        "response": response,
        "trail": trail,
        "reconciliation": rec,
        "brief": brief,
        "citations": [
            {k: d[k] for k in ("file", "fund_name", "effective", "quarter")}
            for d in notes
        ],
        "replaced": [
            {k: d[k] for k in ("file", "effective", "quarter")} for d in replaced
        ],
        "audit_hash": row["entry_hash"],
        "case": None,
    }
    if case_id:
        reviews.save_result(case_id, result)
        result["case"] = handover.view(case_id)
        result["case"].pop("result")
    return result
