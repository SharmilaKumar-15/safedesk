"""The API process: uvicorn app.main:app"""

import logging

from fastapi import FastAPI
from sqlalchemy import text

from app.api import actions, approvals, chat, knowledge, overview, runs
from app.api.deps import DB
from app.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
settings.check()

app = FastAPI(title="SafeDesk", description="An AI support agent that asks before it acts.")
for module in (chat, approvals, runs, actions, knowledge, overview):
    app.include_router(module.router)

if settings.demo_mode:
    from app.demo import business_api, logins

    app.include_router(logins.router)
    app.include_router(business_api.router)


@app.get("/health", tags=["Health"])
def health(db: DB) -> dict:
    db.execute(text("select 1"))
    return {"status": "ok"}
