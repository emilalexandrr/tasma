"""What each person sees at each stage of a case, and the steps between the stages."""

import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import middle_office, planner, reviews
from .audit_logger import append, verify_chain
from .insight import prepare
from .say import when

ASSISTANT = "Sari Niemi"
MIDDLE_OFFICE = "Oskari Lehto"


def _is_open(case):
    return case["closed"] is None


def _client_steps(case, result, booked, fi):
    who, stage = case["advisor"], case["stage"]
    at = when(booked["start"], fi) if booked else None
    if case["kind"] == "outreach":
        # The client has not asked anything, and sees nothing before the executive agrees.
        if not booked or stage == "closed":
            return []
        last = (
            "next",
            "You discuss the matter together. No transactions are initiated beforehand.",
        )
        if stage == "assistant":
            now = f"{who} proposes lunch on {at}. {ASSISTANT} is confirming the reservation."
            return [("now", now), last]
        return [("done", f"Confirmed: {at}."), last]
    if stage == "closed":
        text = (
            f"{who} on käsitellyt yhteydenottonne."
            if fi
            else f"{who} has concluded your enquiry."
        )
        return [("done", text)]
    due = when(case["due"], fi)
    if case["kind"] == "records":
        if fi:
            return [
                ("done", f"{who} on tietoinen asiasta. Teiltä ei edellytetä toimia."),
                ("now", f"Middle office viimeistelee täsmäytyksen. Kuulette meistä viimeistään {due}."),
                ("next", "Vastaus toimitetaan tähän, kun luvut on vahvistettu. Teidän ei tarvitse kysyä uudelleen."),
            ]  # fmt: skip
        return [
            ("done", f"{who} has been informed. No action is required from you."),
            ("now", f"Our middle office is completing the reconciliation. You will hear from us by {due}."),
            ("next", "Your answer will be provided here once the figures are confirmed. There is no need to ask again."),
        ]  # fmt: skip
    figures = not (result.get("brief") or {}).get("figures_withheld")
    if fi:
        first = f"{who} on vastaanottanut kysymyksenne" + (" ja siihen liittyvät salkkutiedot." if figures else ".")  # fmt: skip
        last = "Käsittelette asiaa yhdessä. Yhteydenotto ei käynnistä toimeksiantoja."
    else:
        first = f"{who} has received your question" + (" and the relevant portfolio information." if figures else ".")  # fmt: skip
        last = "You discuss the matter together. This enquiry does not initiate any transactions."
    if stage == "advisor":
        now = (
            f"{who} ehdottaa ajankohtaa viimeistään {due}."
            if fi
            else f"{who} will propose a time by {due}."
        )
        return [("done", first), ("now", now), ("next", last)]
    if stage == "assistant":
        now = (
            f"{who} ehdottaa lounasta {at}. {ASSISTANT} vahvistaa varauksen."
            if fi
            else f"{who} proposes lunch on {at}. {ASSISTANT} is confirming the reservation."
        )
        return [("done", first), ("now", now), ("next", last)]
    done = f"Vahvistettu: {at}." if fi else f"Confirmed: {at}."
    return [("done", first), ("done", done), ("next", last)]


def _desk(case, booked):
    """The working side: whose turn it is, and the one thing to decide."""
    if case["stage"] == "advisor" and case["kind"] != "limit":
        plan = planner.options(
            case, case["advisor"], case["topic"], case["severity"] != "RED" and case["topic"] == "other", case["asked"]
        )  # fmt: skip
        return {"role": "Client executive", "name": case["advisor"], "plan": plan}
    if case["stage"] == "assistant":
        host = case["advisor"]
        # The restaurant learns a name, a time and a headcount. Never the client.
        request = (
            f"We would like to reserve a private room for {booked['guests']} on {when(booked['start'])}, "
            f"for approximately {booked['minutes']} minutes, in the name of {host}. "
            "Kindly confirm availability and provide a booking reference."
        )
        return {
            "role": "Executive assistant",
            "name": ASSISTANT,
            "booking": booked,
            "request": request,
        }
    if case["stage"] == "middle":
        return {
            "role": "Middle office",
            "name": MIDDLE_OFFICE,
            "gap": middle_office.explain(case["client_id"]),
        }
    return {"role": "Client executive", "name": case["advisor"]}


def view(review_id):
    case = reviews.get(review_id)
    if case is None:
        raise KeyError(review_id)
    result = json.loads(case.pop("result") or "{}")
    fi, booked = bool(result.get("finnish")), reviews.booking(review_id)
    who = planner.care(case["client_id"])
    meeting = case["kind"] == "meeting"
    client = {
        "contact": who["contact"],
        "steps": [
            {"state": s, "text": t}
            for s, t in (
                _client_steps(case, result, booked, fi)
                if case["kind"] != "limit"
                else []
            )
        ],
        "prepare": prepare(case["topic"], fi)
        if meeting and case["stage"] != "closed"
        else [],
        "formats": planner.format_choices(case["client_id"], fi)
        if meeting and case["stage"] == "advisor"
        else [],
        "asked": case["asked"],
        # News: the message is only a draft until the client executive says yes.
        "unseen": case["kind"] == "outreach" and case["stage"] in ("advisor", "middle"),
        "booking": {
            "when": when(booked["start"], fi),
            "place": booked["place"],
            "minutes": booked["minutes"],
            "reference": booked["reference"],
        }
        if booked and case["stage"] == "booked"
        else None,
    }
    return {
        **{
            k: case[k]
            for k in ("id", "client_id", "stage", "kind", "topic", "question")
        },
        "due": when(case["due"]),
        "client": client,
        "desk": _desk(case, booked),
        "result": result,
    }


def _ready(review_id, stage):
    if not verify_chain():
        raise RuntimeError(
            "The log has been altered and must be reviewed before proceeding"
        )
    case = reviews.get(review_id)
    if case is None:
        raise KeyError(review_id)
    if case["stage"] != stage or not _is_open(case):
        raise reviews.Conflict("This case has already been updated")
    return case


def prefer(review_id, fmt):
    """The client says how they would like to talk. The suggestion changes at once."""
    case = _ready(review_id, "advisor")
    if fmt not in planner.allowed(planner.care(case["client_id"])):
        raise ValueError("This form of contact is not available for this client")
    reviews.set_preference(review_id, fmt)
    append(case["client_id"], "PREFERENCE", f"Case {review_id}: client prefers {fmt}")
    return view(review_id)


def arrange(review_id, fmt, start):
    """The client executive says yes to one of the current suggestions."""
    case = _ready(review_id, "advisor")
    plan = _desk(case, None).get("plan", [])
    option = next((o for o in plan if (o["format"], o["start"]) == (fmt, start)), None)
    if option is None:
        raise reviews.Conflict("This time is no longer available")
    stage = reviews.hold(review_id, case["advisor"], option)
    append(
        case["client_id"],
        "BOOKED" if stage == "booked" else "REQUESTED",
        f"Case {review_id}: {fmt} {start}",
    )
    return view(review_id)


def confirm(review_id, reference):
    """The assistant has a reference from the restaurant."""
    case = _ready(review_id, "assistant")
    reviews.confirm(review_id, reference)
    append(case["client_id"], "BOOKED", f"Case {review_id}: reference {reference}")
    return view(review_id)


def release(review_id):
    """The middle office accepts the explanation. Waiting questions are asked again."""
    from . import news
    from .gatekeeper import process

    case = _ready(review_id, "middle")
    after = middle_office.bring_up_to_date(case["client_id"])
    if not after["is_reconciled"]:
        raise reviews.Conflict("The records are still not reconciled")
    append(
        case["client_id"], "RECORDS", f"Case {review_id}: reporting copy brought up to date"
    )  # fmt: skip
    mine = None
    for other in reviews.waiting():
        if other["client_id"] == case["client_id"] and other["stage"] == "middle":
            if other["kind"] == "outreach":
                reviews.answered(other["id"])
                item = next(
                    n for n in news.latest() if n["headline"] == other["question"]
                )
                result = news.prepare(item["id"], other["client_id"])
            else:
                result = process(other["client_id"], other["question"])
                reviews.answered(other["id"])
            if other["id"] == review_id:
                mine = result
    return mine


def invite(review_id):
    """A calendar file for the client. It never contains the question or a figure."""
    booked = reviews.booking(review_id)
    if booked is None or booked["status"] != "booked":
        raise KeyError(review_id)
    start = datetime.fromisoformat(booked["start"]).replace(
        tzinfo=ZoneInfo("Europe/Helsinki")
    )
    end = start + timedelta(minutes=booked["minutes"])
    stamp = "%Y%m%dT%H%M%SZ"

    def esc(text):
        for a in "\\,;":
            text = text.replace(a, "\\" + a)
        return text

    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Tasma//Demo//EN",
            "BEGIN:VEVENT",
            f"UID:tasma-{review_id}-{booked['start']}@example.test",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime(stamp)}",
            f"DTSTART:{start.astimezone(timezone.utc).strftime(stamp)}",
            f"DTEND:{end.astimezone(timezone.utc).strftime(stamp)}",
            f"SUMMARY:{esc('Meeting with ' + booked['advisor'])}",
            f"LOCATION:{esc(booked['place'])}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )
