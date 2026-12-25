"""Add the sample businesses: python -m app.demo.seed

Safe to run many times. Businesses that already exist are left as they are.
"""

import random
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import knowledge
from app.config import settings
from app.db import SessionLocal
from app.demo.data import BUSINESSES
from app.demo.logins import demo_key
from app.models import Action, ActionCall, Business, Conversation, Message, Run, RunStep, Staff, now
from app.security import hash_key


def seed(db: Session, with_history: bool = True) -> None:
    for sample in BUSINESSES:
        if db.scalar(select(Business.id).where(Business.slug == sample["slug"])):
            continue
        business = Business(**{key: sample[key] for key in ("slug", "name", "industry", "welcome", "suggestions")})
        db.add(business)
        db.flush()
        db.add(Staff(business_id=business.id, name=sample["staff"], key_hash=hash_key(demo_key(sample["slug"]))))
        for title, content in sample["documents"].items():
            knowledge.add_document(db, business.id, title, content)
        for action in sample["actions"]:
            fields = {key: value for key, value in action.items() if key != "path"}
            db.add(Action(business_id=business.id, url=settings.demo_business_url + action["path"], **fields))
        if with_history:
            _add_history(db, business, sample)
    db.commit()


def _add_history(db: Session, business: Business, sample: dict) -> None:
    """Two weeks of made-up runs, so the overview page has something to show. Marked "Sample customer"."""
    pick = random.Random(business.slug)
    risky_question, simple_question = sample["suggestions"][2:]
    risky = next(action["name"] for action in sample["actions"] if action["mode"] == "ask")
    lookup = sample["actions"][0]["name"]
    for days_ago in range(13, 0, -1):
        for _ in range(pick.randint(2, 9)):
            used_action = pick.random() < 0.6
            status, asked = pick.choice([("succeeded", False)] * 5 + [("succeeded", True)] * 2 + [("rejected", True)])
            question = risky_question if used_action and asked else simple_question
            when = now() - timedelta(days=days_ago, minutes=pick.randint(0, 300))
            conversation = Conversation(
                business_id=business.id,
                customer_name="Sample customer",
                customer_email="sample@example.com",
                created_at=when,
            )
            db.add(conversation)
            db.flush()
            message = Message(conversation_id=conversation.id, role="customer", text=question, created_at=when)
            db.add(message)
            db.flush()
            failed = pick.random() < 0.05
            tokens = pick.randint(900, 3200)
            run = Run(
                business_id=business.id,
                conversation_id=conversation.id,
                message_id=message.id,
                status="failed" if failed else "completed",
                error="Sample failure" if failed else None,
                llm_calls=pick.randint(1, 3),
                input_tokens=tokens,
                output_tokens=tokens // 8,
                cost_usd=tokens * 0.0000065,
                created_at=when,
                updated_at=when,
                finished_at=when + timedelta(seconds=pick.randint(2, 9)),
            )
            db.add(run)
            db.flush()
            db.add(RunStep(run_id=run.id, kind="reply", title="Sample run, made for the demo", created_at=when))
            if used_action:
                db.add(
                    ActionCall(
                        business_id=business.id,
                        run_id=run.id,
                        llm_call_id="sample",
                        action_name=risky if asked else lookup,
                        arguments={},
                        status=status,
                        needed_approval=asked,
                        reason="Sample",
                        decided_by=sample["staff"] if asked else "Safety rule",
                        decided_at=when,
                        created_at=when,
                    )
                )


if __name__ == "__main__":
    if settings.demo_mode:
        with SessionLocal() as session:
            seed(session)
        print("Demo businesses are ready")
