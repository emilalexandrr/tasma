import json

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from data.seed_db import seed

from . import handover, news, reviews
from .audit_logger import append, read, verify_chain
from .gatekeeper import process, profiles
from .models import Arrange, CloseReview, Confirm, Preference, Prepare, QueryRequest
from .paths import ROOT
from .reconciler import reconcile

app = FastAPI(title="Täsmä")
app.mount("/ui", StaticFiles(directory=ROOT / "ui"), name="ui")


@app.middleware("http")
async def always_fresh(request, call_next):
    """Browsers must check for a newer page, so an update shows at once."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "ui" / "index.html")


@app.get("/api/clients")
def clients():
    keep = ("client_id", "client_name", "segment", "rm_name")
    return [
        {
            **{k: p[k] for k in keep},
            "matches": reconcile(p["client_id"])["is_reconciled"],
        }
        for p in profiles()
    ]


@app.get("/api/portfolio/{client_id}")
def portfolio(client_id: str):
    try:
        return reconcile(client_id)
    except KeyError as exc:
        raise HTTPException(404, "Unknown client") from exc


@app.post("/api/query")
def query(req: QueryRequest):
    try:
        return process(req.client_id, req.query, req.model)
    except KeyError as exc:
        raise HTTPException(404, "Unknown client") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/reconcile/{client_id}")
def do_reconcile(client_id: str):
    """Used by the Excel example. Unlike the portfolio view, this is logged."""
    try:
        result = reconcile(client_id)
        ok = result["is_reconciled"]
        append(client_id, "GREEN" if ok else "YELLOW", "Excel reconciliation")
        return result
    except KeyError as exc:
        raise HTTPException(404, "Unknown client") from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/reviews")
def review_list():
    return reviews.waiting()


@app.post("/api/reviews/{review_id}/close")
def close_review(review_id: int, body: CloseReview):
    row = reviews.close(review_id, body.note)
    if row is None:
        raise HTTPException(404, "This case is not open")
    append(row["client_id"], "CLOSED", f"Review {review_id} closed: {body.note}")
    return {"closed": review_id}


def _step(action, *args):
    """Run one step of a case and turn refusals into plain answers."""
    try:
        return action(*args)
    except KeyError as exc:
        raise HTTPException(404, "Unknown case") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except reviews.Conflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/news")
def news_list():
    return news.overview()


@app.post("/api/news/{news_id}/prepare")
def prepare(news_id: str, body: Prepare):
    return _step(news.prepare, news_id, body.client_id)


@app.get("/api/cases/{case_id}")
def case(case_id: int):
    return _step(handover.view, case_id)


@app.post("/api/cases/{case_id}/prefer")
def prefer(case_id: int, body: Preference):
    return _step(handover.prefer, case_id, body.format)


@app.post("/api/cases/{case_id}/arrange")
def arrange(case_id: int, body: Arrange):
    return _step(handover.arrange, case_id, body.format, body.start)


@app.post("/api/cases/{case_id}/confirm")
def confirm(case_id: int, body: Confirm):
    return _step(handover.confirm, case_id, body.reference)


@app.post("/api/cases/{case_id}/release")
def release(case_id: int):
    """Returns the answer to the question that was waiting for the records."""
    return _step(handover.release, case_id)


@app.get("/api/cases/{case_id}/invite.ics")
def invite(case_id: int):
    return Response(
        _step(handover.invite, case_id),
        media_type="text/calendar",
        headers={"Content-Disposition": "attachment; filename=meeting.ics"},
    )


@app.post("/api/reset")
def reset():
    """Start the demonstration again. The log is kept."""
    seed()
    append("ALL", "RESET", "Demonstration restarted")
    return {"reset": True}


@app.get("/api/audit")
def audit():
    return {"entries": read()[-50:], "chain_valid": verify_chain()}


@app.get("/api/results")
def results():
    return json.loads((ROOT / "evals" / "results.json").read_text(encoding="utf-8"))
