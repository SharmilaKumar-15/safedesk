"""Approve or reject an action that is waiting for a person."""

import uuid
from datetime import timedelta

from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.models import ActionCall, Run, RunStep, now
from app.queue import publish_run


class AlreadyDecided(Exception):
    pass


def decide(call_id: uuid.UUID, business_id: uuid.UUID, approve: bool, decided_by: str, note: str = "") -> ActionCall:
    """Save the decision and continue the run once nothing else is waiting.

    The run row is locked first. If two people click at the same moment, the second one sees
    the first decision and gets AlreadyDecided, so an action can never be approved twice.
    """
    with SessionLocal() as db:
        run = db.scalar(
            select(Run)
            .join(ActionCall, ActionCall.run_id == Run.id)
            .where(ActionCall.id == call_id, Run.business_id == business_id)
            .with_for_update(of=Run)
        )
        if run is None:
            raise LookupError("Approval not found")
        call = next(call for call in run.action_calls if call.id == call_id)
        if call.status != "pending":
            raise AlreadyDecided(call.decided_by or call.status)

        call.status = "approved" if approve else "rejected"
        call.decided_by, call.decided_at, call.note = decided_by, now(), note or None
        if not approve:
            call.result = {"message": f"Our team reviewed this request and did not approve it. {note}".strip()}
        db.add(
            RunStep(
                run_id=run.id,
                kind="approval",
                title=f"{decided_by} {'approved' if approve else 'rejected'} {call.action_name}",
                detail={"note": note, "arguments": call.arguments},
            )
        )

        ready = run.status == "waiting_approval" and all(call.status != "pending" for call in run.action_calls)
        if ready:
            run.status, run.attempts, run.next_attempt_at = "queued", 0, None
        db.commit()

    if ready:
        publish_run(run.id)
    return call


def expire_old() -> None:
    """Reject approvals that nobody answered in time, so customers are not left waiting."""
    with SessionLocal() as db:
        oldest = now() - timedelta(hours=settings.approval_expiry_hours)
        old = db.execute(
            select(ActionCall.id, ActionCall.business_id).where(
                ActionCall.status == "pending", ActionCall.created_at < oldest
            )
        ).all()
    for call_id, business_id in old:
        try:
            decide(call_id, business_id, False, "Expired", "Nobody could review it in time. Please contact our team.")
        except AlreadyDecided:
            pass  # someone answered just now
