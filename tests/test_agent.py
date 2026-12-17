from fastapi.testclient import TestClient
from app.main import app


def test_fastpath_and_tool_calling_and_handoff():
    client = TestClient(app)
    assert client.get("/").status_code == 200

    # 1. Sub-millisecond deterministic fast-path (<1ms, 0 tokens)
    r_fast = client.post("/chat", json={"session_id": "t1", "message": "ORD-101"}).json()
    assert r_fast["route"] == "fast_path"
    assert r_fast["estimated_tokens"] == 0
    assert r_fast["tool_calls"][0]["tool_name"] == "lookup_shipment"

    # 2. Structured tool-calling route (reschedule)
    r_llm = client.post("/chat", json={"session_id": "t1", "message": "Please reschedule ORD-101 to tomorrow"}).json()
    assert r_llm["route"] == "llm_tool_call"
    assert r_llm["tool_calls"][0]["tool_name"] == "reschedule_delivery"

    # 3. Human escalation locks session into HUMAN mode
    r_esc = client.post("/chat", json={"session_id": "t1", "message": "Connect me to a human operator"}).json()
    assert r_esc["mode"] == "HUMAN"

    r_locked = client.post("/chat", json={"session_id": "t1", "message": "Hello?"}).json()
    assert r_locked["route"] == "human_handoff_locked"
