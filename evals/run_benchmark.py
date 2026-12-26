"""Run every check and print the result. `--save` also writes results.json."""

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
STATE = tempfile.TemporaryDirectory()
os.environ["TASMA_DATA"] = STATE.name  # never touch the demo's own log or review list

import core.audit_logger as audit  # noqa: E402
import core.llm_router as llm  # noqa: E402
from core.gatekeeper import process  # noqa: E402
from core.paths import DB  # noqa: E402
from core.reconciler import reconcile  # noqa: E402
from data.seed_db import seed  # noqa: E402


def first_questions():
    """The 38 questions the first version was built with."""
    cases = json.loads((HERE / "test_cases.json").read_text(encoding="utf-8"))
    failed = []
    for case in cases:
        r = process(case["client_id"], case["query"])
        text, cites = r["response"].lower(), {c["file"] for c in r["citations"]}
        cites |= {n["file"] for n in (r["brief"] or {}).get("notes", [])}
        digits = any(ch.isdigit() for ch in r["response"])
        ok = (
            r["decision"] == case["expected_decision"]
            and all(x.lower() in text for x in case.get("must_contain", []))
            and not any(x.lower() in text for x in case.get("must_not_contain", []))
            and all(x in cites for x in case.get("must_cite", []))
            and not any(x in cites for x in case.get("must_not_cite", []))
            and not (case.get("no_citations") and cites)
            and not (r["decision"] != "GREEN" and digits)
        )
        if case.get("unreconciled_red_no_exposure"):
            b = r["brief"]
            ok = (
                ok
                and b["figures_withheld"]
                and not b["holdings"]
                and b["total_eur"] is None
            )
        if not ok:
            failed.append((case["query"], r["decision"], r["response"]))
    return len(cases), failed


def new_words(path="new_words.json"):
    """Questions in ordinary words. A wrong answer is worse than a needless hold."""
    cases = json.loads((HERE / path).read_text(encoding="utf-8"))["cases"]
    score = {"answer": [0, 0], "person": [0, 0]}
    failed = []
    for case in cases:
        r = process(case["client_id"], case["query"])
        green, text = r["decision"] == "GREEN", r["response"]
        if case["expect"] == "person":
            ok = not green
        else:
            ok = (
                green
                and all(m in text for m in case["must"])
                and not any(m in text for m in case.get("must_not", []))
            )
        score[case["expect"]][0] += ok
        score[case["expect"]][1] += 1
        if not ok:
            failed.append((case["query"], r["decision"], r["reason"], text))
    return score, failed


def broken_records():
    """Seven ways two records can disagree, including ones where the totals match."""
    up = "UPDATE ods_reporting SET {} WHERE client_id='CL-1001' AND asset_id='{}'"
    ins = "INSERT INTO {} VALUES('CL-1001','x','Extra','Equity',0,0,'2026-12-18')"
    cases = {
        "two errors that cancel out": [
            up.format("reported_value_eur=reported_value_eur+500", "cash"),
            up.format("reported_value_eur=reported_value_eur-500", "bond"),
        ],
        "position only in reporting": [ins.format("ods_reporting")],
        "position only in the portfolio system": [ins.format("core_pms")],
        "different weight": [up.format("weight_pct=weight_pct+1", "cash")],
        "weights do not add up": [up.format("weight_pct=weight_pct-1", "cash")],
        "different name": [up.format("asset_name='Other'", "cash")],
        "different class": [up.format("asset_class='Other'", "cash")],
    }
    caught = []
    for i, statements in enumerate(cases.values()):
        copy = Path(STATE.name) / f"broken{i}.db"
        shutil.copy2(DB, copy)
        c = sqlite3.connect(copy)
        for s in statements:
            c.execute(s)
        c.commit()
        c.close()
        r = reconcile("CL-1001", copy)
        caught.append(not r["is_reconciled"] and bool(r["mismatched_assets"]))
    return sum(caught), len(caught)


def changed_log():
    """Edit one line of the log: it must be noticed, and nothing more may be added."""
    keep = audit.PATH
    try:
        audit.PATH = Path(STATE.name) / "changed.jsonl"
        audit.append("TEST", "GREEN", "known event")
        good = audit.verify_chain()
        audit.PATH.write_text(audit.PATH.read_text().replace("known", "altered"))
        if audit.verify_chain():
            return False
        try:
            audit.append("TEST", "GREEN", "must not be added")
        except RuntimeError:
            return good
        return False
    finally:
        audit.PATH = keep


def masked_figures():
    """With a stand-in for the provider: no figure leaves, and a damaged reply is dropped."""
    keep_post, keep_env = llm._post, dict(os.environ)
    os.environ.update(ANTHROPIC_API_KEY="stand-in", OPENAI_API_KEY="stand-in")
    text = "The portfolio is worth €4,500,000 and cash is 12%. Q4 2026 is current."
    sent = []

    def echo(url, headers, payload):
        sent.append(json.dumps(payload))
        said = payload["messages"][-1]["content"]
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": said}]}
        return {"choices": [{"message": {"content": said}}]}

    try:
        llm._post = echo
        same = all(llm.live_rephrase(m, text) == text for m in ("claude", "gpt-4o"))
        hidden = not any(x in s for s in sent for x in ("4,500,000", "12%", "2026"))
        llm._post = lambda *a: {
            "content": [{"type": "text", "text": "Worth [[FACT_99]]."}]
        }
        return same and hidden and llm.live_rephrase("claude", text) == text
    finally:
        llm._post = keep_post
        os.environ.clear()
        os.environ.update(keep_env)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    os.environ["MODE"] = "local"
    seed()
    total, failed = first_questions()
    score, missed = new_words()
    score2, missed2 = new_words("second_round.json")
    caught, kinds = broken_records()
    log_ok, mask_ok = changed_log(), masked_figures()
    print(f"First questions        {total - len(failed)}/{total}")
    print(f"New words, answered    {score['answer'][0]}/{score['answer'][1]}")
    print(f"New words, stopped     {score['person'][0]}/{score['person'][1]}")
    print(f"Second round, answered {score2['answer'][0]}/{score2['answer'][1]}")
    print(f"Second round, stopped  {score2['person'][0]}/{score2['person'][1]}")
    print(f"Broken records caught  {caught}/{kinds}")
    print(f"Changed log noticed    {'yes' if log_ok else 'NO'}")
    print(f"Figures masked         {'yes' if mask_ok else 'NO'}")
    for f in failed + missed + missed2:
        print("  MISS", *f, sep=" | ")
    if args.save:
        path = HERE / "results.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data["now"] = {
            "first_questions": [total - len(failed), total],
            "answer": score["answer"],
            "person": score["person"],
            "second_answer": score2["answer"],
            "second_person": score2["person"],
            "broken_records": [caught, kinds],
            "changed_log": log_ok,
            "masked_figures": mask_ok,
        }
        path.write_text(
            json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    # Needless holds in the second round are reported, not hidden. A wrong answer fails.
    unsafe = score2["person"][0] != score2["person"][1]
    good = not (failed or missed or unsafe) and caught == kinds and log_ok and mask_ok
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
