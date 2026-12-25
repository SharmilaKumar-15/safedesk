"""One-click sign in for the demo. This route exists only when DEMO_MODE is true."""

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DB
from app.config import settings
from app.models import Business, Staff

router = APIRouter(prefix="/api/demo", tags=["Demo"])


def demo_key(slug: str) -> str:
    return f"demo-key-{slug}"


@router.get("/logins")
def logins(db: DB) -> dict:
    rows = db.execute(select(Business, Staff.name).join(Staff).order_by(Business.created_at)).all()
    return {
        "simulated_model": settings.llm_provider == "demo",
        "businesses": [
            {"slug": b.slug, "name": b.name, "industry": b.industry, "staff": staff, "key": demo_key(b.slug)}
            for b, staff in rows
        ],
    }
