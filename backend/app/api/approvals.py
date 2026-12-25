"""The approval inbox."""

import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app import approvals
from app.api.deps import DB, CurrentStaff
from app.models import ActionCall

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


class DecisionBody(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=300)


@router.get("")
def list_approvals(staff: CurrentStaff, db: DB, show: Literal["waiting", "decided"] = "waiting") -> list[dict]:
    query = select(ActionCall).where(ActionCall.business_id == staff.business_id, ActionCall.needed_approval)
    if show == "waiting":
        query = query.where(ActionCall.status == "pending").order_by(ActionCall.created_at)
    else:
        query = query.where(ActionCall.status != "pending").order_by(ActionCall.decided_at.desc())
    return [_view(call) for call in db.scalars(query.limit(50))]


@router.post("/{call_id}/decision")
def decide(call_id: uuid.UUID, body: DecisionBody, staff: CurrentStaff) -> dict:
    try:
        call = approvals.decide(call_id, staff.business_id, body.approve, staff.name, body.note.strip())
    except LookupError as error:
        raise HTTPException(404, "Approval not found") from error
    except approvals.AlreadyDecided as error:
        raise HTTPException(409, f"Already decided by {error}") from error
    return {"id": call.id, "status": call.status}


def _view(call: ActionCall) -> dict:
    conversation = call.run.conversation
    return {
        "id": call.id,
        "run_id": call.run_id,
        "action": call.action_name,
        "arguments": call.arguments,
        "reason": call.reason,
        "status": call.status,
        "decided_by": call.decided_by,
        "decided_at": call.decided_at,
        "note": call.note,
        "created_at": call.created_at,
        "customer": {"name": conversation.customer_name, "email": conversation.customer_email},
        "message": call.run.message.text,
    }
