"""Typed tool registry for structured agent tool-calling (generic logistics/support domain)."""

SHIPMENTS = {
    "ORD-101": {"status": "OUT_FOR_DELIVERY", "eta": "18:30", "city": "Islamabad"},
    "ORD-204": {"status": "PROCESSING", "eta": "Tomorrow 14:00", "city": "Lahore"},
}


def lookup_shipment(order_id: str) -> dict:
    key = order_id.strip().upper()
    record = SHIPMENTS.get(key)
    if not record:
        return {"found": False, "order_id": key, "message": "Order ID not found"}
    return {"found": True, "order_id": key, **record}


def reschedule_delivery(order_id: str, new_slot: str) -> dict:
    key = order_id.strip().upper()
    if key not in SHIPMENTS:
        return {"updated": False, "order_id": key, "error": "Unknown order_id"}
    SHIPMENTS[key]["eta"] = new_slot
    return {"updated": True, "order_id": key, "new_eta": new_slot}


OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "lookup_shipment",
            "description": "Fetch live shipment status and ETA by order ID (e.g. ORD-101).",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reschedule_delivery",
            "description": "Update delivery time slot for an existing order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "new_slot": {"type": "string"},
                },
                "required": ["order_id", "new_slot"],
            },
        },
    },
]
