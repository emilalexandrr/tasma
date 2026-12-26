"""Where things live. Tests point TASMA_DATA at a temporary folder."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "data" / "notes"
STATE = Path(os.environ.get("TASMA_DATA", ROOT / "data"))
DB = STATE / "wealth_ops.db"
AUDIT = STATE / "audit_log.jsonl"
