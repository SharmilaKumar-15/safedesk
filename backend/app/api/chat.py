"""Public endpoints for customers. A conversation's random id works as its password."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select

from app.api.deps import DB
from app.models import Business, Conversation, Message, Run
from app.queue import publish_run

router = APIRouter(prefix="/api", tags=["Customer chat"])
MAX_MESSAGES = 100


class NewConversation(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr


class NewMessage(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.get("/businesses/{slug}")
def business_info(slug: str, db: DB) -> dict:
    business = _business(db, slug)
    return {
        "slug": business.slug,
        "name": business.name,
        "industry": business.industry,
        "welcome": business.welcome,
        "suggestions": business.suggestions,
    }


@router.post("/businesses/{slug}/conversations", status_code=201)
def start_conversation(slug: str, body: NewConversation, db: DB) -> dict:
    business = _business(db, slug)
    conversation = Conversation(business_id=business.id, customer_name=body.name, customer_email=body.email.lower())
    db.add(conversation)
    db.commit()
    return {"id": conversation.id}


@router.get("/conversations/{conversation_id}")
def read_conversation(conversation_id: uuid.UUID, db: DB) -> dict:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    return {
        "id": conversation.id,
        "typing": _is_working(db, conversation_id),
        "messages": [
            {"id": m.id, "role": m.role, "text": m.text, "sources": m.sources, "created_at": m.created_at}
            for m in conversation.messages
        ],
    }


@router.post("/conversations/{conversation_id}/messages", status_code=202)
def send_message(conversation_id: uuid.UUID, body: NewMessage, db: DB) -> dict:
    """Save the message and queue the work. The answer comes later, so this request returns at once."""
    # The lock stops two quick clicks from starting two runs.
    conversation = db.get(Conversation, conversation_id, with_for_update=True)
    if conversation is None:
        raise HTTPException(404, "Conversation not found")
    if _is_working(db, conversation_id):
        raise HTTPException(409, "Please wait for the current answer")
    count = db.scalar(select(func.count()).where(Message.conversation_id == conversation_id))
    if count >= MAX_MESSAGES:
        raise HTTPException(429, "This conversation is full. Please start a new one")

    message = Message(conversation_id=conversation_id, role="customer", text=body.text.strip())
    db.add(message)
    db.flush()
    run = Run(business_id=conversation.business_id, conversation_id=conversation_id, message_id=message.id)
    db.add(run)
    db.commit()
    publish_run(run.id)
    return {"run_id": run.id}


def _business(db: DB, slug: str) -> Business:
    business = db.scalar(select(Business).where(Business.slug == slug))
    if business is None:
        raise HTTPException(404, "Business not found")
    return business


def _is_working(db: DB, conversation_id: uuid.UUID) -> bool:
    working = select(Run.id).where(Run.conversation_id == conversation_id, Run.status.in_(["queued", "running"]))
    return db.scalar(working.limit(1)) is not None
