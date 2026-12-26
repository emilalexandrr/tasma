"""Exercise the HTTP interface. No server, key or network needed."""

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
STATE = tempfile.TemporaryDirectory()
os.environ["TASMA_DATA"] = STATE.name

from fastapi.testclient import TestClient  # noqa: E402

from core.api import app  # noqa: E402
from data.seed_db import seed  # noqa: E402


def main():
    seed()
    c = TestClient(app)
    for path in ("/", "/ui/app.js", "/ui/app.css", "/api/results", "/api/reviews"):
        assert c.get(path).status_code == 200, path
    assert [x["matches"] for x in c.get("/api/clients").json()] == [True, False, True]
    for client, question, decision in [
        ("CL-1001", "What is my cash position?", "GREEN"),
        ("CL-1002", "Please confirm my portfolio balance", "YELLOW"),
        ("CL-1003", "We are worried about succession. Should we sell?", "RED"),
    ]:
        r = c.post("/api/query", json={"client_id": client, "query": question})
        assert r.status_code == 200 and r.json()["decision"] == decision, r.text
    waiting = c.get("/api/reviews").json()
    assert len(waiting) == 2
    url = f"/api/reviews/{waiting[0]['id']}/close"
    assert c.post(url, json={"note": "Called the client"}).status_code == 200
    assert c.post(url, json={"note": "Called again"}).status_code == 404
    assert len(c.get("/api/reviews").json()) == 1
    assert c.post("/api/reconcile/CL-1002").json()["discrepancy_eur"] == 14200
    assert (
        c.post("/api/query", json={"client_id": "none", "query": "Cash?"}).status_code
        == 404
    )
    assert (
        c.post("/api/query", json={"client_id": "CL-1001", "query": "  "}).status_code
        == 422
    )
    log = c.get("/api/audit").json()
    assert log["chain_valid"] and len(log["entries"]) == 5
    print("HTTP checks passed")


if __name__ == "__main__":
    main()
