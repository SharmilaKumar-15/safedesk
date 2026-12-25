"""Tests use a real PostgreSQL, because locking and vector search are the parts most worth testing."""

import os

ADMIN_URL = os.environ.get("TEST_ADMIN_URL", "postgresql+psycopg://safedesk:safedesk@localhost:5433/safedesk")
TEST_URL = ADMIN_URL.rsplit("/", 1)[0] + "/safedesk_test"
os.environ.update(DATABASE_URL=TEST_URL, DEMO_MODE="true", LLM_PROVIDER="demo", ACTION_ALLOWED_HOSTS="testserver")
os.environ["DEMO_BUSINESS_URL"] = "http://testserver/demo-business"

import copy  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select, text  # noqa: E402

from app import actions  # noqa: E402
from app.agent import process_run  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.demo import business_api  # noqa: E402
from app.demo.logins import demo_key  # noqa: E402
from app.demo.seed import seed  # noqa: E402
from app.llm.demo import DemoLLM  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Run  # noqa: E402

FIRST_RECORDS = copy.deepcopy(business_api.RECORDS)


@pytest.fixture(scope="session", autouse=True)
def database():
    with create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT").connect() as admin:
        admin.execute(text("DROP DATABASE IF EXISTS safedesk_test WITH (FORCE)"))
        admin.execute(text("CREATE DATABASE safedesk_test"))
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION vector"))
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def fresh_data(database, monkeypatch):
    """Start every test with the three sample businesses and no history."""
    monkeypatch.setattr(settings, "llm_provider", "demo")
    monkeypatch.setattr(actions.time, "sleep", lambda _seconds: None)
    business_api.RECORDS.clear()
    business_api.RECORDS.update(copy.deepcopy(FIRST_RECORDS))
    business_api._done.clear()
    with SessionLocal() as db:
        db.execute(text("TRUNCATE businesses CASCADE"))
        seed(db, with_history=False)


@pytest.fixture
def queue(monkeypatch) -> list:
    """Collect published run ids instead of using RabbitMQ."""
    published = []
    for module in ("app.api.chat", "app.api.runs", "app.approvals", "app.worker"):
        monkeypatch.setattr(f"{module}.publish_run", published.append)
    return published


@pytest.fixture
def client(monkeypatch, queue) -> TestClient:
    client = TestClient(app)
    monkeypatch.setattr(
        actions.httpx, "request", lambda method, url, timeout, **options: client.request(method, url, **options)
    )
    return client


class Desk:
    """Small helper that acts as the customer, the worker and the staff member."""

    def __init__(self, client: TestClient, queue: list, slug: str = "urban-cart", email: str = "arjun@example.com"):
        self.client, self.queue = client, queue
        self.staff = {"X-Staff-Key": demo_key(slug)}
        body = {"name": "Arjun", "email": email}
        self.chat = client.post(f"/api/businesses/{slug}/conversations", json=body).json()["id"]

    def send(self, text: str):
        return self.client.post(f"/api/conversations/{self.chat}/messages", json={"text": text})

    def work(self, llm=None) -> None:
        while self.queue:
            process_run(self.queue.pop(0), llm or DemoLLM())

    def ask(self, text: str, llm=None) -> str:
        assert self.send(text).status_code == 202
        self.work(llm)
        return self.last_message()

    def last_message(self) -> str:
        return self.client.get(f"/api/conversations/{self.chat}").json()["messages"][-1]["text"]

    def waiting(self) -> list[dict]:
        return self.client.get("/api/approvals", headers=self.staff).json()

    def decide(self, approve: bool, note: str = "", call_id: str | None = None):
        call_id = call_id or self.waiting()[0]["id"]
        body = {"approve": approve, "note": note}
        return self.client.post(f"/api/approvals/{call_id}/decision", json=body, headers=self.staff)

    def run(self) -> Run:
        with SessionLocal() as db:
            run = db.scalar(select(Run).where(Run.conversation_id == self.chat).order_by(Run.created_at.desc()))
            _ = run.action_calls, run.steps
            return run


@pytest.fixture
def desk(client, queue) -> Desk:
    return Desk(client, queue)


@pytest.fixture
def open_desk(client, queue):
    return lambda **options: Desk(client, queue, **options)
