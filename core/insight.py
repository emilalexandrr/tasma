"""What the client may see while a person takes over: facts, never an opinion.

The same facts are shown whether the client wants to buy, sell or do nothing. Comments
from fund notes ("the buffer is strong") are left out, because next to "should we
sell?" they would read as advice.
"""

import re
import sqlite3
from contextlib import closing

from .knowledge_base import current
from .paths import DB
from .say import asset, day, money, pct

TOPICS = [
    (
        "family",
        r"succession|inherit|estate|generation|divorc|died|death|passed away|daughter|son\b|wife|husband|father|mother|perin|sukupolv|avioer|kuol|isäni|äitini",
    ),
    (
        "worry",
        r"news|media|press|worr|concern|panic|afraid|scandal|uutis|huol|maine",
    ),
    ("forecast", r"\bwill\b.*\b(be|worth|grow|rise|fall)\b|next year|forecast|ennust"),
    (
        "trade",
        r"sell|buy|dump|invest|get out|exit|switch|move|reduce|increase|good time|myy|osta|sijoit|vaihta",
    ),
]
PREPARE = {
    "family": [
        (
            "Who else should take part in the discussion?",
            "Kenen muun tulisi osallistua keskusteluun?",
        ),
        (
            "Which documents are already in place, such as a will or a shareholders’ agreement?",
            "Mitä asiakirjoja on jo laadittu, kuten testamentti tai osakassopimus?",
        ),
    ],
    "worry": [
        (
            "Which reports have prompted your question?",
            "Mitkä uutiset herättivät kysymyksenne?",
        ),
        (
            "Is there a date by which you need to reach a decision?",
            "Onko päätöksellenne määräaikaa?",
        ),
    ],
    "forecast": [
        (
            "What are your liquidity needs, and when do they arise?",
            "Millaisia likviditeettitarpeita teillä on, ja milloin?",
        ),
        (
            "What level of fluctuation in value is acceptable to you?",
            "Millainen arvonvaihtelu on teille hyväksyttävää?",
        ),
    ],
    "trade": [
        (
            "When might you require access to these funds?",
            "Milloin saatatte tarvita näitä varoja?",
        ),
        (
            "Have your investment objectives or horizon changed?",
            "Ovatko sijoitustavoitteenne tai sijoitushorisonttinne muuttuneet?",
        ),
    ],
    "other": [
        (
            "Which decision would this information support?",
            "Mitä päätöstä tämä tieto tukisi?",
        )
    ],
}


def topic_of(question):
    text = question.lower()
    return next((name for name, rx in TOPICS if re.search(rx, text)), "other")


def prepare(topic, fi):
    return [pair[1 if fi else 0] for pair in PREPARE[topic]]


def _commitment(client_id):
    with closing(sqlite3.connect(DB)) as c:
        row = c.execute(
            "SELECT committed_eur FROM commitments WHERE client_id=? AND asset_id='infra'",
            (client_id,),
        ).fetchone()
    return row[0] if row else None


def picture(client_id, q, rec, answered):
    """The portfolio as one bar, with what was asked about marked, and the sums."""
    if not rec["is_reconciled"]:
        return None
    fi, total = q["finnish"], rec["total_core_eur"]
    held = {h["asset_id"]: h for h in rec["holdings"]}
    marked = [a for a in q["assets"] if a in held]
    lines, inner = [], None

    bond = current("bond")[0]
    if "issuer" in q["facts"] and "bond" in held and bond:
        fund, share = held["bond"], float(bond["issuer_share"])
        value = fund["market_value_eur"] * share / 100
        of_all = round(100 * value / total, 2)
        name = bond["issuer"]
        marked = ["bond"]
        inner = {"name": name, "eur": value, "of_fund": share, "of_all": of_all}
        fund_pct = pct(fund["weight_pct"], fi)
        lines += (
            [
                f"{name}: {pct(share, fi)} rahastosta {fund['asset_name']}, jonka osuus salkustanne on {fund_pct}.",
                f"Välillinen sijoituksenne on noin {money(value, fi)} eli {pct(of_all, fi)} koko salkusta.",
            ]
            if fi
            else [
                f"{name} represents {pct(share)} of {fund['asset_name']}, which is {fund_pct} of your portfolio.",
                f"Your indirect exposure is approximately {money(value)}, or {pct(of_all)} of your total portfolio.",
            ]
        )
    elif not answered:
        for a in marked:
            h = held[a]
            lines.append(
                f"{asset(h['asset_name'], fi)}: {money(h['market_value_eur'], fi)}, {pct(h['weight_pct'], fi)} "
                + ("salkustanne." if fi else "of your portfolio.")
            )
        if not marked:
            n, asof = len(held), day(rec["core_as_of"], fi)
            lines.append(
                f"Salkkunne markkina-arvo {asof} oli {money(total, fi)}, yhteensä {n} sijoitusta."
                if fi
                else f"The market value of your portfolio was {money(total)} on {asof}, across {n} positions."
            )

    # A payment that is already confirmed matters to cash, the fund and the whole.
    committed, infra = _commitment(client_id), current("infra")[0]
    relevant = {"infra", "cash"} & set(marked) or "call" in q["facts"] or not marked
    if (
        committed
        and infra
        and relevant
        and not ({"fee", "yield", "valuation", "prices"} & set(q["facts"]))
    ):
        due = committed * float(infra["call_share"]) / 100
        share, cash = float(infra["call_share"]), held.get("cash")
        if "call" in q["facts"]:
            marked = ["infra"]
        month = infra["call_month_fi" if fi else "call_month"]
        lines.append(
            f"Seuraava pääomakutsu: {pct(share, fi)} sitoumuksestanne ({money(committed, fi)}) eli {money(due, fi)}, {month}."
            if fi
            else f"Next capital call: {pct(share)} of your {money(committed)} commitment, or {money(due)}, due in {month}."
        )
        if cash and "cash" not in q["assets"]:
            lines.append(
                f"Käteisvarat tällä hetkellä: {money(cash['market_value_eur'], fi)}."
                if fi
                else f"Current cash position: {money(cash['market_value_eur'])}."
            )
    return {
        "segments": [
            {
                "name": h["asset_name"],
                "eur": h["market_value_eur"],
                "weight": 100 * h["market_value_eur"] / total,
                "marked": h["asset_id"] in marked or not marked,
            }
            for h in sorted(rec["holdings"], key=lambda h: -h["market_value_eur"])
        ],
        "inner": inner,
        "lines": lines,
        "as_of": rec["core_as_of"],
    }
