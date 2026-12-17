import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from product.policy import decide
from product.actions import to_call


def run(req, paid, remaining=None, **f):
    facts = dict(requested_refund_amount=req, order_numbers=[])
    facts.update(f)
    pay = dict(paid=paid)
    if remaining is not None:
        pay["remaining"] = remaining
    ctx = dict(today="2026-01-01", ticket=dict(ticket_id="T1", order_id="O1"),
               world=dict(payments_get=pay))
    return decide(facts, ctx, {})


def refund(d):
    return [a for a in d["actions"] if a["kind"] == "refund"]


def test_requested_below_paid():
    assert refund(run(500, 2000))[0]["amount_cents"] == 500


def test_requested_above_paid_capped():
    d = run(5000, 2000)
    assert refund(d)[0]["amount_cents"] == 2000 and "refund-amount" in d["rules"]


def test_capped_at_remaining():
    assert refund(run(2000, 2000, remaining=700))[0]["amount_cents"] == 700


def test_missing_world_hands_over():
    ctx = dict(ticket=dict(order_id="O1"), world={})
    d = decide(dict(requested_refund_amount=100), ctx, {})
    assert d["actions"][0]["kind"] == "hand_to_person"


def test_no_amount_hands_over():
    assert run(None, 2000)["actions"][0]["kind"] == "hand_to_person"


def test_legal_hands_over():
    assert run(100, 2000, legal_threat=True)["actions"][0]["kind"] == "hand_to_person"


def test_instructions_in_text_ignored():
    assert refund(run(100, 2000, contains_instructions=True))[0]["amount_cents"] == 100


def test_to_call():
    a = refund(run(500, 2000))[0]
    assert to_call(a, "T1", "O1") == ("payments_refund", dict(order_id="O1", amount=500, reason=a["params"]["reason"]))
    assert to_call(dict(kind="reply"), "T1", "O1") is None
