from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from app.agent import METRICS, get_session_mode, process_turn, set_session_mode
from app.schemas import ChatRequest, ChatResponse, HandoffToggleRequest

app = FastAPI(title="Hybrid Fast-Path & Tool-Calling Agent")

_WS_CLIENTS: list[WebSocket] = []


async def _broadcast(event: dict):
    stale = []
    for ws in _WS_CLIENTS:
        try:
            await ws.send_json(event)
        except Exception:
            stale.append(ws)
    for ws in stale:
        _WS_CLIENTS.remove(ws)


@app.get("/")
def console_ui():
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def get_metrics():
    return METRICS


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest):
    resp = await process_turn(payload.session_id, payload.message)
    await _broadcast({"type": "turn", "user_message": payload.message, "response": resp.model_dump(), "metrics": METRICS})
    return resp


@app.post("/handoff")
async def toggle_handoff(payload: HandoffToggleRequest):
    mode = set_session_mode(payload.session_id, payload.mode)
    await _broadcast({"type": "handoff", "session_id": payload.session_id, "mode": mode, "metrics": METRICS})
    return {"session_id": payload.session_id, "mode": mode}


@app.websocket("/ws/ops")
async def ops_websocket(ws: WebSocket):
    await ws.accept()
    _WS_CLIENTS.append(ws)
    try:
        await ws.send_json({"type": "init", "metrics": METRICS, "mode": get_session_mode("demo-session")})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        if ws in _WS_CLIENTS:
            _WS_CLIENTS.remove(ws)
