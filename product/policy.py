"""Support desk policy. Pure: no I/O, no clock, stdlib only."""
import re


def _int(v):
    if isinstance(v, bool) or not isinstance(v, int):
        return None
    return v


def _first_int(d, keys):
    for k in keys:
        v = _int(d.get(k))
        if v is not None:
            return v
    return None


_MONEY = re.compile(
    r"(?:[$€£]\s*(\d[\d,]*)(?:\.(\d{1,2}))?)"
    r"|(?:(\d[\d,]*)(?:\.(\d{1,2}))?\s*(?:usd|eur|gbp|dollars?|euros?|pounds?)\b)",
    re.I)


def _amount_from_text(text):
    """Amount (cents) the customer names, only if exactly one distinct amount."""
    found = set()
    for m in _MONEY.finditer(text or ""):
        whole = (m.group(1) or m.group(3)).replace(",", "")
        frac = (m.group(2) or m.group(4) or "").ljust(2, "0")
        found.add(int(whole) * 100 + int(frac or 0))
    return found.pop() if len(found) == 1 else None


def _person(reason, rules=None):
    rules = rules or []
    return {
        "actions": [{"kind": "hand_to_person", "line_id": None, "amount_cents": 0,
                     "rules": rules, "params": {"reason": reason}}],
        "held": [], "rules": rules, "summary": "Handed to a person: " + reason,
    }


def decide(facts, ctx, cfg):
    facts = facts or {}
    world = ctx.get("world") or {}

    # Safety and legal matters are never decided by the desk.
    if facts.get("injury_or_safety") or facts.get("legal_threat"):
        return _person("safety or legal matter")

    ticket = ctx.get("ticket") or {}
    order_id = ticket.get("order_id")
    if not order_id:
        orders = facts.get("order_numbers") or []
        order_id = orders[0] if len(orders) == 1 else None

    requested = _int(facts.get("requested_refund_amount"))
    if requested is None and facts.get("names_amount"):
        # Facts carry no money; read the named amount as data from the text.
        requested = _amount_from_text(ticket.get("text"))
    if requested is None or requested <= 0 or not order_id:
        return _person("no clear refund request or order", ["refund-amount"])

    # Paid amount comes from the world (payments_get), not from customer text.
    pay = world.get("payments_get")
    if not isinstance(pay, dict) or "error" in pay:
        return _person("payment record not available", ["refund-amount"])
    paid = _first_int(pay, ["paid", "paid_amount", "amount_paid", "paid_cents"])
    if paid is None or paid <= 0:
        return _person("paid amount unknown", ["refund-amount"])

    # refund-amount: the requested amount, never more than what was paid.
    amount = min(requested, paid)
    # The payment tool refuses above the remaining amount: cap there too.
    remaining = _first_int(pay, ["remaining", "remaining_amount", "refundable"])
    if remaining is None and any(k in pay for k in ("refunded", "credited")):
        remaining = paid - (_int(pay.get("refunded")) or 0) - (_int(pay.get("credited")) or 0)
    if remaining is not None:
        amount = min(amount, remaining)
    if amount <= 0:
        return _person("nothing left to refund", ["refund-amount"])

    rules = ["refund-amount"]
    text = "We have issued a refund of %d.%02d for your order %s." % (
        amount // 100, amount % 100, order_id)
    return {
        "actions": [
            {"kind": "refund", "line_id": order_id, "amount_cents": amount,
             "rules": rules, "params": {"reason": "Customer refund request (refund-amount)"}},
            {"kind": "reply", "line_id": None, "amount_cents": 0,
             "rules": rules, "params": {"text": text}},
        ],
        "held": [], "rules": rules,
        "summary": "Refund %d cents on %s (min of requested and paid)" % (amount, order_id),
    }
