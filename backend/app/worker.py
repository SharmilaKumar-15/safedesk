"""The worker process: python -m app.worker

One thread handles runs from RabbitMQ. A second thread, the sweeper, repairs anything that got stuck.
"""

import logging
import threading
import time
from datetime import timedelta

import pika
from sqlalchemy import or_, select, update

from app import approvals
from app.agent import process_run
from app.config import settings
from app.db import SessionLocal
from app.llm import create_llm
from app.models import Run, now
from app.queue import consume_runs, publish_run

log = logging.getLogger("safedesk.worker")
SWEEP_SECONDS = 5


def sweep() -> None:
    """Find runs that lost their queue message or their worker, and queue them again.

    Sending a run twice is harmless, because only one worker can claim it.
    """
    with SessionLocal() as db:
        # The worker died: nothing was saved for a long time. The new claim replaces its lock.
        db.execute(
            update(Run)
            .where(Run.status == "running", Run.updated_at < now() - timedelta(seconds=settings.stale_run_seconds))
            .values(status="queued", next_attempt_at=None, updated_at=now() - timedelta(minutes=1))
        )
        db.commit()
        due = db.scalars(
            select(Run.id)
            .where(Run.status == "queued", Run.updated_at < now() - timedelta(seconds=8))
            .where(or_(Run.next_attempt_at.is_(None), Run.next_attempt_at <= now()))
            .order_by(Run.updated_at)
            .limit(100)
        ).all()
    for run_id in due:
        publish_run(run_id)
    approvals.expire_old()


def _sweep_forever() -> None:
    while True:
        time.sleep(SWEEP_SECONDS)
        try:
            sweep()
        except Exception:
            log.exception("The sweeper failed, trying again soon")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    settings.check()
    llm = create_llm()
    threading.Thread(target=_sweep_forever, daemon=True).start()
    while True:
        try:
            consume_runs(lambda run_id: process_run(run_id, llm))
        except (pika.exceptions.AMQPError, OSError) as error:
            log.warning("Lost RabbitMQ, connecting again in 3 seconds: %r", error)
            time.sleep(3)


if __name__ == "__main__":
    main()
