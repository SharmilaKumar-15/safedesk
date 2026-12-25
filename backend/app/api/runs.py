"""Runs and their step-by-step audit log."""

import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import DB, CurrentStaff
from app.models import Run
from app.queue import publish_run

router = APIRouter(prefix="/api/runs", tags=["Runs"])


@router.get("")
def list_runs(staff: CurrentStaff, db: DB, conversation_id: uuid.UUID | None = None) -> list[dict]:
    query = select(Run).where(Run.business_id == staff.business_id)
    if conversation_id:
        query = query.where(Run.conversation_id == conversation_id)
    return [_view(run) for run in db.scalars(query.order_by(Run.created_at.desc()).limit(50))]


@router.get("/{run_id}")
def read_run(run_id: uuid.UUID, staff: CurrentStaff, db: DB) -> dict:
    run = _find(db, run_id, staff.business_id)
    steps = [
        {
            "id": step.id,
            "kind": step.kind,
            "title": step.title,
            "detail": step.detail,
            "duration_ms": step.duration_ms,
            "created_at": step.created_at,
        }
        for step in run.steps
    ]
    waiting = [
        {"id": call.id, "action": call.action_name, "arguments": call.arguments, "reason": call.reason}
        for call in run.action_calls
        if call.status == "pending"
    ]
    return {**_view(run), "steps": steps, "waiting": waiting}


@router.post("/{run_id}/retry", status_code=202)
def retry_run(run_id: uuid.UUID, staff: CurrentStaff, db: DB) -> dict:
    """Continue a failed run from its last saved step."""
    run = _find(db, run_id, staff.business_id, lock=True)
    if run.status != "failed":
        raise HTTPException(409, "Only a failed run can be tried again")
    run.status, run.attempts, run.next_attempt_at, run.finished_at = "queued", 0, None, None
    db.commit()
    publish_run(run.id)
    return {"id": run.id, "status": run.status}


def _find(db: DB, run_id: uuid.UUID, business_id: uuid.UUID, lock: bool = False) -> Run:
    query = select(Run).where(Run.id == run_id, Run.business_id == business_id)
    run = db.scalar(query.with_for_update() if lock else query)
    if run is None:
        raise HTTPException(404, "Run not found")
    return run


def _view(run: Run) -> dict:
    return {
        "id": run.id,
        "conversation_id": run.conversation_id,
        "customer": run.conversation.customer_name,
        "message": run.message.text,
        "status": run.status,
        "error": run.error,
        "llm_calls": run.llm_calls,
        "tokens": run.input_tokens + run.output_tokens,
        "cost_usd": run.cost_usd,
        "created_at": run.created_at,
        "finished_at": run.finished_at,
    }
