"""Help articles that the agent answers from."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app import knowledge
from app.api.deps import DB, CurrentStaff
from app.models import Chunk, Document

router = APIRouter(prefix="/api/documents", tags=["Knowledge"])


class NewDocument(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=50_000)


@router.get("")
def list_documents(staff: CurrentStaff, db: DB) -> list[dict]:
    rows = db.execute(
        select(Document, func.count(Chunk.id))
        .outerjoin(Chunk, Chunk.document_id == Document.id)
        .where(Document.business_id == staff.business_id)
        .group_by(Document.id)
        .order_by(Document.title)
    )
    return [{"id": d.id, "title": d.title, "content": d.content, "chunks": chunks} for d, chunks in rows]


@router.post("", status_code=201)
def add_document(body: NewDocument, staff: CurrentStaff, db: DB) -> dict:
    document = knowledge.add_document(db, staff.business_id, body.title.strip(), body.content)
    db.commit()
    return {"id": document.id}


@router.get("/search")
def search(q: Annotated[str, Query(min_length=1, max_length=500)], staff: CurrentStaff, db: DB) -> list[dict]:
    """Test what the agent would find for a question."""
    return knowledge.search(db, staff.business_id, q)


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, staff: CurrentStaff, db: DB) -> None:
    document = db.scalar(select(Document).where(Document.id == document_id, Document.business_id == staff.business_id))
    if document is None:
        raise HTTPException(404, "Document not found")
    db.delete(document)
    db.commit()
