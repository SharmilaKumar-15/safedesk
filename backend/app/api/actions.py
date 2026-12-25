"""Actions the agent may take, and the safety rule for each one."""

import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.actions import url_fields
from app.api.deps import DB, CurrentStaff
from app.config import settings
from app.models import Action
from app.security import encrypt, is_allowed_url

router = APIRouter(prefix="/api/actions", tags=["Actions"])


class Parameter(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,40}$")
    type: Literal["string", "number", "boolean"] = "string"
    description: str = Field(default="", max_length=200)
    required: bool = True


class Rule(BaseModel):
    mode: Literal["allow", "ask", "block"] = "ask"
    limit_field: str | None = None
    limit_value: float | None = Field(default=None, ge=0, le=1_000_000_000)


class NewAction(Rule):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,50}$")
    description: str = Field(min_length=1, max_length=500)
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "POST"
    url: str = Field(max_length=500)
    parameters: list[Parameter] = []
    authorization: str | None = Field(default=None, max_length=2000)


@router.get("")
def list_actions(staff: CurrentStaff, db: DB) -> list[dict]:
    query = select(Action).where(Action.business_id == staff.business_id).order_by(Action.created_at, Action.name)
    return [_view(action) for action in db.scalars(query)]


@router.post("", status_code=201)
def add_action(body: NewAction, staff: CurrentStaff, db: DB) -> dict:
    if not is_allowed_url(body.url):
        raise HTTPException(
            422, f"The address must use one of these hosts: {', '.join(sorted(settings.allowed_hosts))}"
        )
    if missing := url_fields(body.url) - {p.name for p in body.parameters if p.required}:
        raise HTTPException(422, f"The address uses inputs that are not required inputs: {', '.join(sorted(missing))}")
    schema = {
        "type": "object",
        "properties": {p.name: {"type": p.type, "description": p.description} for p in body.parameters},
        "required": [p.name for p in body.parameters if p.required],
        "additionalProperties": False,
    }
    action = Action(
        business_id=staff.business_id,
        name=body.name,
        description=body.description,
        method=body.method,
        url=body.url,
        parameters=schema,
        encrypted_auth=encrypt(body.authorization) if body.authorization else None,
    )
    _set_rule(action, body)
    db.add(action)
    try:
        db.commit()
    except IntegrityError as error:
        raise HTTPException(409, "An action with this name already exists") from error
    return _view(action)


@router.patch("/{action_id}")
def change_rule(action_id: uuid.UUID, body: Rule, staff: CurrentStaff, db: DB) -> dict:
    action = _find(db, action_id, staff.business_id)
    _set_rule(action, body)
    db.commit()
    return _view(action)


@router.delete("/{action_id}", status_code=204)
def delete_action(action_id: uuid.UUID, staff: CurrentStaff, db: DB) -> None:
    db.delete(_find(db, action_id, staff.business_id))
    db.commit()


def _set_rule(action: Action, rule: Rule) -> None:
    if rule.limit_field:
        if action.parameters["properties"].get(rule.limit_field, {}).get("type") != "number":
            raise HTTPException(422, "The limit must use an input that is a number")
        if rule.limit_value is None:
            raise HTTPException(422, "Enter the highest amount that can run without approval")
    action.mode = rule.mode
    action.limit_field = rule.limit_field
    action.limit_value = rule.limit_value if rule.limit_field else None


def _find(db: DB, action_id: uuid.UUID, business_id: uuid.UUID) -> Action:
    action = db.scalar(select(Action).where(Action.id == action_id, Action.business_id == business_id))
    if action is None:
        raise HTTPException(404, "Action not found")
    return action


def _view(action: Action) -> dict:
    return {
        "id": action.id,
        "name": action.name,
        "description": action.description,
        "method": action.method,
        "url": action.url,
        "parameters": action.parameters,
        "mode": action.mode,
        "limit_field": action.limit_field,
        "limit_value": action.limit_value,
        "has_authorization": action.encrypted_auth is not None,  # the credential itself is never returned
    }
