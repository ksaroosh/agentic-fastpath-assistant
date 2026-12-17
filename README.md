# Hybrid Fast-Path & Tool-Calling Agent (`FastAPI + WebSockets + HITL`)

A compact reference architecture demonstrating how production messaging agents combine a **sub-millisecond (`< 1ms`) deterministic fast-path**, **structured LLM tool-calling**, **Human-in-the-Loop (HITL) operator takeover**, and **real-time WebSocket AIOps telemetry** (latency + token-cost savings).

> **Architectural Showcase:** Distilled from a live production WhatsApp operations platform into a clean, domain-neutral 5-module reference repo—with zero commercial SaaS business logic exposed. Runs out-of-the-box in offline Demo Mode or live with `OPENAI_API_KEY`.

---

## Architecture

```mermaid
flowchart LR
    M["Inbound Message"] --> LOCK{"HITL Session Lock?<br/>(mode == HUMAN)"}
    LOCK -->|"Locked"| SUP["Suppress Bot Auto-Reply"]
    LOCK -->|"BOT Mode"| FP["Deterministic Fast-Path<br/>(<1ms · 0 LLM Tokens)"]
    FP -->|"Matched"| OUT["Response + Telemetry"]
    FP -->|"Unmatched"| LLM["Structured Tool-Calling Agent<br/>(lookup / reschedule)"]
    LLM --> OUT
    OUT --> WS["WebSocket /ws/ops<br/>Live Console & HITL Toggle"]
```

---

## Codebase Layout

- `app/fastpath.py` — Sub-millisecond regex/intent interceptor for high-frequency deterministic lookups and human-escalation triggers (`0` LLM tokens).
- `app/tools.py` — Typed tool definitions (`lookup_shipment`, `reschedule_delivery`) + OpenAI function schemas.
- `app/agent.py` — Hybrid orchestrator managing `BOT` vs `HUMAN` handoff locks, fast-path routing, LLM tool-calling, and token-savings telemetry.
- `app/main.py` & `static/index.html` — FastAPI + WebSocket server with a **split-screen Customer Chat Simulator & Live AIOps Console**.
- `tests/test_agent.py` — `pytest` suite verifying fast-path routing, tool execution, and HITL handoff gating.

---

## Quickstart

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open **`http://127.0.0.1:8000/`** to test the split-screen simulator and live WebSocket telemetry console.

## Running Tests

```bash
pytest -v
```
