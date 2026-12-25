"""Database tables.

Business ─┬─ Staff
          ├─ Document ── Chunk
          ├─ Action                       (an API call the agent may make, with its rule)
          └─ Conversation ─┬─ Message
                           └─ Run ─┬─ ActionCall   (one use of an action, and its approval)
                                   └─ RunStep      (the audit log)
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

EMBEDDING_SIZE = 512


def now() -> datetime:
    return datetime.now(UTC)


def new_id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=now)


def belongs_to(table: str) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey(f"{table}.id", ondelete="CASCADE"), index=True)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = new_id()
    slug: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    industry: Mapped[str]
    welcome: Mapped[str] = mapped_column(Text)
    suggestions: Mapped[list] = mapped_column(JSONB, default=list)
    daily_budget_usd: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal(5))
    created_at: Mapped[datetime] = created()


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    name: Mapped[str]
    key_hash: Mapped[str] = mapped_column(unique=True)

    business: Mapped[Business] = relationship()


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    title: Mapped[str]
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = created()

    chunks: Mapped[list["Chunk"]] = relationship(cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    document_id: Mapped[uuid.UUID] = belongs_to("documents")
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_SIZE))


class Action(Base):
    __tablename__ = "actions"
    __table_args__ = (UniqueConstraint("business_id", "name"),)

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    name: Mapped[str]
    description: Mapped[str] = mapped_column(Text)
    method: Mapped[str]
    url: Mapped[str] = mapped_column(Text)
    parameters: Mapped[dict] = mapped_column(JSONB)  # JSON Schema
    encrypted_auth: Mapped[str | None] = mapped_column(Text)

    # The rule: allow, ask or block. With "ask", amounts up to the limit run without a person.
    mode: Mapped[str] = mapped_column(default="ask")
    limit_field: Mapped[str | None]
    limit_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = created()


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    customer_name: Mapped[str]
    customer_email: Mapped[str]
    created_at: Mapped[datetime] = created()

    business: Mapped[Business] = relationship()
    messages: Mapped[list["Message"]] = relationship(order_by="Message.id")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    conversation_id: Mapped[uuid.UUID] = belongs_to("conversations")
    role: Mapped[str]  # customer or agent
    text: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = created()


class Run(Base):
    """The agent's work on one customer message."""

    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_business_created", "business_id", "created_at"),
        Index("ix_runs_status_updated", "status", "updated_at"),
    )

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("businesses.id", ondelete="CASCADE"))
    conversation_id: Mapped[uuid.UUID] = belongs_to("conversations")
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"))

    # queued -> running -> completed | failed, with waiting_approval in between when needed
    status: Mapped[str] = mapped_column(default="queued")
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(default=0)
    lock_token: Mapped[uuid.UUID | None]
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # The exact messages sent to the model. Saved after each step, so any worker can continue.
    transcript: Mapped[list] = mapped_column(JSONB, default=list)
    sources: Mapped[list] = mapped_column(JSONB, default=list)

    llm_calls: Mapped[int] = mapped_column(default=0)
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal(0))

    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conversation: Mapped[Conversation] = relationship()
    message: Mapped[Message] = relationship()
    steps: Mapped[list["RunStep"]] = relationship(order_by="RunStep.id")
    action_calls: Mapped[list["ActionCall"]] = relationship(order_by="ActionCall.created_at")


class ActionCall(Base):
    """One use of an action. Its id is also the idempotency key sent to the business API."""

    __tablename__ = "action_calls"

    id: Mapped[uuid.UUID] = new_id()
    business_id: Mapped[uuid.UUID] = belongs_to("businesses")
    run_id: Mapped[uuid.UUID] = belongs_to("runs")
    action_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("actions.id", ondelete="SET NULL"))
    llm_call_id: Mapped[str]
    action_name: Mapped[str]
    arguments: Mapped[dict] = mapped_column(JSONB)

    # pending -> approved | rejected,  approved -> running -> succeeded | failed,  or blocked
    status: Mapped[str] = mapped_column(index=True)
    needed_approval: Mapped[bool] = mapped_column(default=False)
    reason: Mapped[str] = mapped_column(Text, default="")
    result: Mapped[dict | None] = mapped_column(JSONB)
    decided_by: Mapped[str | None]
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()

    run: Mapped[Run] = relationship(back_populates="action_calls")
    action: Mapped[Action | None] = relationship()


class RunStep(Base):
    """Audit log. Rows are only ever added, never changed."""

    __tablename__ = "run_steps"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    run_id: Mapped[uuid.UUID] = belongs_to("runs")
    kind: Mapped[str]  # search, model, rule, approval, action, reply or error
    title: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    duration_ms: Mapped[int | None]
    created_at: Mapped[datetime] = created()
