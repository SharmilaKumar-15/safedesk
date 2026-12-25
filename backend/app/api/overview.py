"""Numbers for the overview page."""

from collections import Counter
from datetime import timedelta

from fastapi import APIRouter
from sqlalchemy import Date, case, cast, func, select

from app.api.deps import DB, CurrentStaff
from app.models import ActionCall, Run, now

router = APIRouter(prefix="/api", tags=["Overview"])
DAYS = 14


@router.get("/me")
def me(staff: CurrentStaff) -> dict:
    business = staff.business
    return {
        "name": staff.name,
        "business": {"name": business.name, "slug": business.slug, "industry": business.industry},
    }


@router.get("/overview")
def overview(staff: CurrentStaff, db: DB) -> dict:
    today = now().date()
    first_day = today - timedelta(days=DAYS - 1)
    day = cast(Run.created_at, Date)
    mine = Run.business_id == staff.business_id

    rows = db.execute(
        select(day, func.count(), func.sum(Run.cost_usd)).where(mine, day >= first_day).group_by(day)
    ).all()
    by_day = {date: (count, float(cost)) for date, count, cost in rows}
    days = [first_day + timedelta(days=offset) for offset in range(DAYS)]

    statuses = dict(
        db.execute(select(Run.status, func.count()).where(mine, day >= first_day).group_by(Run.status)).all()
    )
    needed_person = db.scalar(
        select(func.count(func.distinct(Run.id)))
        .join(ActionCall, ActionCall.run_id == Run.id)
        .where(mine, day >= first_day, Run.status == "completed", ActionCall.needed_approval)
    )
    completed = statuses.get("completed", 0)
    finished = completed + statuses.get("failed", 0)

    outcome = case(
        (ActionCall.status == "pending", "waiting"),
        (ActionCall.status.in_(["rejected", "blocked", "failed"]), ActionCall.status),
        (ActionCall.needed_approval, "approved"),
        else_="automatic",
    )
    outcomes = Counter(
        dict(
            db.execute(
                select(outcome, func.count())
                .where(ActionCall.business_id == staff.business_id, cast(ActionCall.created_at, Date) >= first_day)
                .group_by(outcome)
            ).all()
        )
    )
    return {
        "days": [{"date": d, "runs": by_day.get(d, (0, 0))[0], "cost_usd": by_day.get(d, (0, 0))[1]} for d in days],
        "total_runs": sum(statuses.values()),
        "without_person_percent": round(100 * (completed - needed_person) / finished) if finished else None,
        "waiting": outcomes["waiting"],
        "failed": statuses.get("failed", 0),
        "cost_today_usd": by_day.get(today, (0, 0))[1],
        "daily_budget_usd": staff.business.daily_budget_usd,
        "outcomes": {
            name: outcomes[name] for name in ["automatic", "approved", "waiting", "rejected", "blocked", "failed"]
        },
    }
