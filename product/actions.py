"""Map non-built-in action kinds to world tool calls."""


def to_call(action, subject, order_id):
    kind = action.get("kind")
    params = action.get("params") or {}
    if kind == "refund":
        return "payments_refund", {
            "order_id": order_id,
            "amount": action.get("amount_cents"),
            "reason": params.get("reason") or "Customer refund request",
        }
    if kind == "reply_customer":
        return "helpdesk_reply", {"ticket_id": subject, "text": params.get("text", "")}
    return None
