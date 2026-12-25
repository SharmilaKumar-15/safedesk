"""Shared request helpers."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Staff
from app.security import hash_key

DB = Annotated[Session, Depends(get_db)]


def current_staff(db: DB, x_staff_key: Annotated[str, Header()] = "") -> Staff:
    """Find who is calling. Their business comes from the key, so one business can never read another's data."""
    staff = db.scalar(select(Staff).where(Staff.key_hash == hash_key(x_staff_key)))
    if staff is None:
        raise HTTPException(401, "Sign in with a valid staff key")
    return staff


CurrentStaff = Annotated[Staff, Depends(current_staff)]
