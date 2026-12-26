"""Append-only SHA-256 chain for this single-process portfolio demo."""

import hashlib
import json
import threading
from datetime import datetime, timezone
from uuid import uuid4

from .paths import AUDIT as PATH

_LOCK = threading.Lock()


def _hash(obj):
    return hashlib.sha256(
        json.dumps(
            obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()


def _read_raw():
    if not PATH.exists():
        return []
    rows = []
    for line in PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
    return rows


def read():
    try:
        return _read_raw()
    except (json.JSONDecodeError, OSError):
        return []


def verify_chain():
    try:
        rows = _read_raw()
    except (json.JSONDecodeError, OSError):
        return False
    prev = "0" * 64
    for row in rows:
        if not isinstance(row, dict):
            return False
        if not {
            "timestamp",
            "event_id",
            "client_id",
            "decision",
            "summary",
            "prev_hash",
            "entry_hash",
        } <= set(row):
            return False
        data = {k: v for k, v in row.items() if k != "entry_hash"}
        if (
            row.get("prev_hash") != prev
            or not isinstance(row.get("entry_hash"), str)
            or _hash(data) != row.get("entry_hash")
        ):
            return False
        prev = row["entry_hash"]
    return True


def append(client_id, decision, summary):
    with _LOCK:
        if not verify_chain():
            raise RuntimeError("Audit chain verification failed; refusing to append.")
        entries = read()
        prev = entries[-1]["entry_hash"] if entries else "0" * 64
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_id": str(uuid4()),
            "client_id": client_id,
            "decision": decision,
            "summary": summary,
            "prev_hash": prev,
        }
        row["entry_hash"] = _hash(row)
        PATH.parent.mkdir(exist_ok=True)
        with PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
        return row
