"""
Hybrid Agent Orchestrator:
1. Checks Human-in-the-Loop (HITL) session lock.
2. Attempts <1ms deterministic fast-path routing (0 LLM tokens).
3. Falls back to structured LLM tool-calling (OpenAI SDK or offline demo fallback).
4. Records AIOps latency & token-savings telemetry.
"""

import json
import os
import re
import time
from app.fastpath import try_fast_path
from app.schemas import ChatResponse, ModeType, ToolCallLog
from app.tools import OPENAI_TOOLS, lookup_shipment, reschedule_delivery

SESSION_MODES: dict[str, ModeType] = {}
METRICS = {"total_turns": 0, "fast_path_hits": 0, "llm_turns": 0, "tokens_used": 0, "tokens_saved_est": 0}


def set_session_mode(session_id: str, mode: ModeType) -> ModeType:
    SESSION_MODES[session_id] = mode
    return mode


def get_session_mode(session_id: str) -> ModeType:
    return SESSION_MODES.get(session_id, "BOT")


def _offline_tool_caller(message: str) -> tuple[str, list[ToolCallLog], int]:
    """Deterministic stand-in when OPENAI_API_KEY is not configured."""
    oid_match = re.search(r"(ORD-\d{3})", message, re.IGNORECASE)
    oid = oid_match.group(1).upper() if oid_match else "ORD-101"

    if any(w in message.lower() for w in ("reschedule", "change", "move", "tomorrow", "evening", "pm")):
        slot = "Tomorrow 19:00" if "tomorrow" in message.lower() else "20:00 Tonight"
        res = reschedule_delivery(oid, slot)
        log = ToolCallLog(tool_name="reschedule_delivery", arguments={"order_id": oid, "new_slot": slot}, result=res)
        reply = (
            f"Done — rescheduled {oid} to {res['new_eta']}."
            if res.get("updated")
            else f"Unable to reschedule {oid}: {res.get('error')}."
        )
        return reply, [log], 185

    if oid_match:
        res = lookup_shipment(oid)
        log = ToolCallLog(tool_name="lookup_shipment", arguments={"order_id": oid}, result=res)
        reply = (
            f"Checked {oid}: currently {res['status']} in {res['city']} (ETA {res['eta']})."
            if res["found"]
            else f"No shipment record found for {oid} (try ORD-101 or ORD-204)."
        )
        return reply, [log], 160

    return (
        "I can track shipments (e.g., 'Where is ORD-101?'), reschedule delivery windows "
        "('Reschedule ORD-101 to tomorrow'), or connect you with a human operator.",
        [],
        120,
    )


async def process_turn(session_id: str, message: str) -> ChatResponse:
    t0 = time.perf_counter()
    METRICS["total_turns"] += 1
    mode = get_session_mode(session_id)

    if mode == "HUMAN":
        elapsed = round((time.perf_counter() - t0) * 1000, 3)
        return ChatResponse(
            session_id=session_id,
            reply="[Human Takeover Active — Bot auto-reply suppressed while operator handles conversation]",
            route="human_handoff_locked",
            mode="HUMAN",
            latency_ms=elapsed,
            estimated_tokens=0,
        )

    fast = try_fast_path(message)
    if fast is not None:
        reply, calls, escalate = fast
        if escalate:
            mode = set_session_mode(session_id, "HUMAN")
        elapsed = round((time.perf_counter() - t0) * 1000, 3)
        METRICS["fast_path_hits"] += 1
        METRICS["tokens_saved_est"] += 180
        return ChatResponse(
            session_id=session_id,
            reply=reply,
            route="fast_path",
            mode=mode,
            latency_ms=elapsed,
            estimated_tokens=0,
            tool_calls=calls,
        )

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key and not api_key.startswith("sk-dummy"):
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=api_key)
        tool_fns = {"lookup_shipment": lookup_shipment, "reschedule_delivery": reschedule_delivery}
        msgs = [
            {"role": "system", "content": "You are a concise operations assistant. Use tools for order tracking and rescheduling."},
            {"role": "user", "content": message},
        ]
        first = await client.chat.completions.create(model="gpt-4o-mini", messages=msgs, tools=OPENAI_TOOLS)
        choice = first.choices[0].message
        tokens = first.usage.total_tokens if first.usage else 180
        logs: list[ToolCallLog] = []

        if choice.tool_calls:
            msgs.append(choice)
            for tc in choice.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                out = tool_fns[tc.function.name](**args)
                logs.append(ToolCallLog(tool_name=tc.function.name, arguments=args, result=out))
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(out)})
            second = await client.chat.completions.create(model="gpt-4o-mini", messages=msgs)
            reply = second.choices[0].message.content or ""
            tokens += second.usage.total_tokens if second.usage else 90
        else:
            reply = choice.content or ""
    else:
        reply, logs, tokens = _offline_tool_caller(message)

    elapsed = round((time.perf_counter() - t0) * 1000, 3)
    METRICS["llm_turns"] += 1
    METRICS["tokens_used"] += tokens
    return ChatResponse(
        session_id=session_id,
        reply=reply,
        route="llm_tool_call",
        mode=mode,
        latency_ms=elapsed,
        estimated_tokens=tokens,
        tool_calls=logs,
    )
