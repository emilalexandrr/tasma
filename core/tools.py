"""Two read-only functions an agent platform could call. Not an MCP server."""

from .audit_logger import append
from .knowledge_base import current
from .reconciler import reconcile


def get_client_portfolio(client_id):
    result = reconcile(client_id)
    ok = result["is_reconciled"]
    append(client_id, "GREEN" if ok else "YELLOW", "Tool: portfolio lookup")
    return result


def get_current_fund_note(fund):
    doc, _ = current(fund)
    append("SYSTEM", "GREEN" if doc else "YELLOW", f"Tool: note lookup, {fund}")
    return doc
