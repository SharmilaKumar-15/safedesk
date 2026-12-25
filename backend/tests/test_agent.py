"""The agent loop from the customer's message to the final reply."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import update

from app import approvals, worker
from app.agent import FAILED_MESSAGE, WAITING_MESSAGE, process_run
from app.config import settings
from app.db import SessionLocal
from app.demo.business_api import RECORDS
from app.llm import LLMReply, ToolRequest
from app.models import ActionCall, Business, Run, now


class ScriptedLLM:
    """Plays back fixed steps. A step is a reply text, a list of (action, arguments), or an error."""

    def __init__(self, *steps):
        self.steps, self.seen = list(steps), []

    def complete(self, system, messages, tools):
        self.seen.append(messages)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            return LLMReply(step, [{"type": "text", "text": step}], cost_usd=0.01)
        requests = [ToolRequest(uuid.uuid4().hex, name, arguments) for name, arguments in step]
        content = [{"type": "tool_use", "id": r.id, "name": r.name, "input": r.arguments} for r in requests]
        return LLMReply("", content, requests, cost_usd=0.01)


def refund(order_id, amount):
    return [("refund_order", {"order_id": order_id, "amount": amount, "reason": "test"})]


# ---------- Normal use ----------


def test_answers_from_documents(desk):
    assert "3 to 5 working days" in desk.ask("How long does delivery take?")
    assert desk.run().status == "completed"


def test_small_refund_runs_without_a_person(desk):
    assert "refund of ₹349" in desk.ask("I want a refund for ORD-1002, the case does not fit")
    assert RECORDS["ORD-1002"]["status"] == "refunded"
    assert desk.waiting() == []


def test_large_refund_waits_then_runs_after_approval(desk):
    assert desk.ask("I want a refund for ORD-1001, it arrived damaged") == WAITING_MESSAGE
    assert RECORDS["ORD-1001"]["status"].startswith("delivered")  # nothing happened yet
    assert desk.run().status == "waiting_approval"
    assert desk.waiting()[0]["arguments"]["amount"] == 2499

    assert desk.decide(True).status_code == 200
    desk.work()
    assert "refund of ₹2,499" in desk.last_message()
    assert RECORDS["ORD-1001"]["status"] == "refunded"
    assert [step.kind for step in desk.run().steps][-4:] == ["approval", "action", "model", "reply"]


def test_rejected_refund_never_runs_and_the_note_reaches_the_customer(desk):
    desk.ask("I want a refund for ORD-1001, it arrived damaged")
    desk.decide(False, "Please send a photo first.")
    desk.work()
    assert "Please send a photo first." in desk.last_message()
    assert RECORDS["ORD-1001"]["status"].startswith("delivered")


@pytest.mark.parametrize(
    ("slug", "message", "answer"),
    [
        ("citycare-clinic", "When is my appointment APT-301?", "Dr. Rao"),
        ("citycare-clinic", "Please move my appointment APT-301 to 2027-01-12", WAITING_MESSAGE),
        ("citycare-clinic", "What should I bring to my first visit?", "photo ID"),
        ("harbor-hotel", "I need a late checkout for BKG-501", "2 PM"),
        ("harbor-hotel", "Is breakfast included?", "garden restaurant"),
        ("urban-cart", "Where is my order ORD-1003?", "arriving tomorrow"),
        ("urban-cart", "Please delete my account", "not allowed"),
    ],
)
def test_same_code_serves_every_industry(open_desk, slug, message, answer):
    assert answer in open_desk(slug=slug).ask(message)


# ---------- Safety ----------


def test_customer_cannot_touch_another_customers_order(open_desk):
    stranger = open_desk(email="stranger@example.com")
    assert "could not find" in stranger.ask("I want a refund for ORD-1002, it is broken")
    assert RECORDS["ORD-1002"]["status"].startswith("delivered")


def test_splitting_a_refund_does_not_avoid_the_limit(desk):
    desk.ask("a", ScriptedLLM(refund("ORD-1001", 400) + refund("ORD-1002", 300), "unused"))
    assert [call.status for call in desk.run().action_calls] == ["succeeded", "pending"]


def test_a_refund_approved_by_a_person_does_not_use_up_the_limit(desk):
    desk.ask("I want a refund for ORD-1001, it arrived damaged")
    desk.decide(True)
    desk.work()
    assert "refund of ₹349" in desk.ask("I want a refund for ORD-1002, the case does not fit")


def test_invalid_or_unknown_actions_are_refused(desk):
    llm = ScriptedLLM([("refund_order", {"order_id": "all"}), ("drop_database", {})], "Sorry, that did not work.")
    assert desk.ask("a", llm) == "Sorry, that did not work."
    assert [call.status for call in desk.run().action_calls] == ["failed", "failed"]
    assert all(result["is_error"] for result in llm.seen[1][-1]["content"])


def test_rule_changed_after_approval_is_respected(desk):
    desk.ask("a", ScriptedLLM(refund("ORD-1001", 2499)))
    action = next(a for a in desk.client.get("/api/actions", headers=desk.staff).json() if a["name"] == "refund_order")
    desk.client.patch(f"/api/actions/{action['id']}", json={"mode": "block"}, headers=desk.staff)
    desk.decide(True)
    desk.work(ScriptedLLM("Sorry"))
    assert desk.run().action_calls[0].status == "blocked"
    assert RECORDS["ORD-1001"]["status"].startswith("delivered")


def test_daily_budget_stops_the_agent(desk):
    with SessionLocal() as db:
        db.execute(update(Business).values(daily_budget_usd=0))
        db.commit()
    assert desk.ask("How long does delivery take?") == FAILED_MESSAGE
    assert "budget" in desk.run().error


def test_endless_loop_is_stopped(desk):
    look_up = [("get_order", {"order_id": "ORD-1001"})]
    assert desk.ask("a", ScriptedLLM(*[look_up] * 20)) == FAILED_MESSAGE
    assert desk.run().llm_calls == settings.max_llm_calls


# ---------- Failures ----------


def test_the_same_run_delivered_twice_is_handled_once(desk):
    desk.send("How long does delivery take?")
    run_id = desk.queue[0]
    desk.queue.append(run_id)
    desk.work()
    assert desk.run().llm_calls == 1


def test_worker_crash_after_the_refund_does_not_refund_twice(desk):
    """The business API did the refund, but the worker died before saving the result."""
    llm = ScriptedLLM(refund("ORD-1002", 349), "Done")
    desk.ask("a", llm)
    run = desk.run()
    with SessionLocal() as db:
        long_ago = now() - timedelta(hours=1)
        db.execute(update(ActionCall).values(status="running", result=None))
        transcript = run.transcript[:2]
        db.execute(update(Run).values(status="running", transcript=transcript, updated_at=long_ago))
        db.commit()

    worker.sweep()
    assert desk.queue == [run.id]
    desk.work(ScriptedLLM("Done again"))
    call = desk.run().action_calls[0]
    assert call.status == "succeeded"  # without the idempotency key this would be "already refunded"
    assert "refund of ₹349" in call.result["message"]


def test_model_errors_are_retried_then_reported(desk):
    down = ConnectionError("model is down")
    desk.ask("a", ScriptedLLM(down))
    assert desk.run().status == "queued"
    process_run(desk.run().id, ScriptedLLM("too early"))
    assert desk.run().status == "queued"  # the delay is not over yet

    for _ in range(2):
        with SessionLocal() as db:
            db.execute(update(Run).values(next_attempt_at=now(), updated_at=now() - timedelta(minutes=1)))
            db.commit()
        worker.sweep()
        desk.work(ScriptedLLM(down))
    assert desk.run().status == "failed"
    assert desk.last_message() == FAILED_MESSAGE

    assert desk.client.post(f"/api/runs/{desk.run().id}/retry", headers=desk.staff).status_code == 202
    desk.work(ScriptedLLM("Back again"))
    assert desk.last_message() == "Back again"


def test_a_run_waits_until_every_approval_is_answered(desk):
    both = [("refund_order", {"order_id": o, "amount": 900, "reason": "x"}) for o in ("ORD-1001", "ORD-1003")]
    desk.ask("a", ScriptedLLM(both))
    first, second = desk.waiting()
    desk.decide(True, call_id=first["id"])
    assert desk.queue == []
    desk.decide(False, call_id=second["id"])
    assert len(desk.queue) == 1
    desk.work(ScriptedLLM("One was approved."))
    assert [call.status for call in desk.run().action_calls] == ["succeeded", "rejected"]


def test_old_approvals_expire(desk):
    desk.ask("a", ScriptedLLM(refund("ORD-1001", 2499)))
    with SessionLocal() as db:
        db.execute(update(ActionCall).values(created_at=now() - timedelta(hours=settings.approval_expiry_hours + 1)))
        db.commit()
    approvals.expire_old()
    assert desk.run().action_calls[0].status == "rejected"
    assert desk.run().status == "queued"
