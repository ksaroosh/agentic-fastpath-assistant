"""
Sub-millisecond (<1ms) Deterministic Fast-Path Router.
Intercepts high-frequency deterministic intents without invoking an LLM,
saving token cost and eliminating model latency.
"""

import re
from typing import Optional
from app.schemas import ToolCallLog
from app.tools import lookup_shipment

_GREETING_RE = re.compile(r"^(hi|hello|salam|assalam[a-z\s]*|hey)[!.\s]*$", re.IGNORECASE)
_DIRECT_TRACK_RE = re.compile(r"^(?:track|status)?\s*#?(ORD-\d{3})\s*$", re.IGNORECASE)
_HUMAN_RE = re.compile(r"\b(human|agent|operator|person|representative|staff)\b", re.IGNORECASE)


def try_fast_path(message: str) -> Optional[tuple[str, list[ToolCallLog], bool]]:
    """
    Returns (reply_text, tool_calls, trigger_human_handoff) if matched, else None.
    """
    cleaned = message.strip()

    if _GREETING_RE.match(cleaned):
        return (
            "Hello! Share an order ID (e.g., ORD-101) to track, ask to reschedule a slot, or request a human operator.",
            [],
            False,
        )

    if _HUMAN_RE.search(cleaned):
        return (
            "Escalating your conversation to a live operations specialist. Automated replies are now paused.",
            [],
            True,
        )

    m = _DIRECT_TRACK_RE.match(cleaned)
    if m:
        oid = m.group(1).upper()
        res = lookup_shipment(oid)
        call_log = ToolCallLog(tool_name="lookup_shipment", arguments={"order_id": oid}, result=res)
        if res["found"]:
            return (f"Order {oid} is {res['status']} ({res['city']}) — ETA: {res['eta']}.", [call_log], False)
        return (f"Could not find order {oid}. Try ORD-101 or ORD-204.", [call_log], False)

    return None
