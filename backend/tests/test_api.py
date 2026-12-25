"""Access rules, limits and the action caller."""

from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from app import actions
from app.db import SessionLocal
from app.models import Action
from app.security import decrypt

NEW_ACTION = {
    "name": "find_store",
    "description": "Find the nearest store",
    "method": "GET",
    "url": "http://testserver/stores/{city}",
    "parameters": [{"name": "city"}],
    "authorization": "Bearer top-secret",
}


@pytest.mark.parametrize("path", ["approvals", "runs", "actions", "documents", "overview", "me"])
def test_staff_pages_need_a_key(client, path):
    assert client.get(f"/api/{path}").status_code == 401
    assert client.get(f"/api/{path}", headers={"X-Staff-Key": "wrong"}).status_code == 401


def test_one_business_cannot_see_or_change_another(desk, open_desk):
    desk.ask("I want a refund for ORD-1001, it arrived damaged")
    call_id, run_id = desk.waiting()[0]["id"], desk.run().id
    hotel = open_desk(slug="harbor-hotel")
    assert hotel.waiting() == []
    assert hotel.decide(True, call_id=call_id).status_code == 404
    assert hotel.client.get(f"/api/runs/{run_id}", headers=hotel.staff).status_code == 404
    action = desk.client.get("/api/actions", headers=desk.staff).json()[0]
    assert hotel.client.delete(f"/api/actions/{action['id']}", headers=hotel.staff).status_code == 404


def test_two_people_clicking_at_once_decide_only_once(desk):
    desk.ask("I want a refund for ORD-1001, it arrived damaged")
    call_id = desk.waiting()[0]["id"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: desk.decide(True, call_id=call_id).status_code, range(8)))
    assert sorted(codes) == [200] + [409] * 7
    assert len(desk.queue) == 1


def test_second_message_waits_for_the_first_answer(desk):
    assert desk.send("How long does delivery take?").status_code == 202
    assert desk.send("Hello?").status_code == 409


def test_actions_cannot_call_hosts_outside_the_allow_list(desk):
    for url in ("http://169.254.169.254/latest", "http://testserver@evil.com/", "file:///etc/passwd", "http://{city}/"):
        response = desk.client.post("/api/actions", json={**NEW_ACTION, "url": url}, headers=desk.staff)
        assert response.status_code == 422, url


def test_saved_credentials_are_encrypted_and_never_returned(desk):
    response = desk.client.post("/api/actions", json=NEW_ACTION, headers=desk.staff)
    assert response.status_code == 201
    assert response.json()["has_authorization"] is True
    assert "top-secret" not in response.text
    with SessionLocal() as db:
        action = db.get_one(Action, response.json()["id"])
        assert "top-secret" not in action.encrypted_auth
        assert decrypt(action.encrypted_auth) == "Bearer top-secret"


def test_limit_must_use_a_number_input(desk):
    action = desk.client.get("/api/actions", headers=desk.staff).json()[0]
    body = {"mode": "ask", "limit_field": "order_id", "limit_value": 5}
    assert desk.client.patch(f"/api/actions/{action['id']}", json=body, headers=desk.staff).status_code == 422


def test_documents_can_be_added_searched_and_deleted(desk):
    body = {"title": "Gift cards", "content": "Gift cards are valid for two years."}
    document_id = desk.client.post("/api/documents", json=body, headers=desk.staff).json()["id"]
    assert "two years" in desk.ask("How long are gift cards valid?")
    assert desk.client.delete(f"/api/documents/{document_id}", headers=desk.staff).status_code == 204
    found = desk.client.get("/api/documents/search?q=gift cards", headers=desk.staff).json()
    assert "Gift cards" not in [item["title"] for item in found]


def test_overview_counts(desk):
    desk.ask("I want a refund for ORD-1002, the case does not fit")
    desk.ask("I want a refund for ORD-1001, it arrived damaged")
    data = desk.client.get("/api/overview", headers=desk.staff).json()
    assert (data["total_runs"], data["waiting"], data["without_person_percent"]) == (2, 1, 100)
    assert data["outcomes"]["automatic"] == 3
    assert data["days"][-1]["runs"] == 2


@pytest.mark.parametrize(
    ("answers", "ok", "attempts"),
    [([500, 200], True, 2), ([400], False, 1), ([429, 503, 500], False, 3), ([None, 200], True, 2)],
)
def test_only_temporary_failures_are_retried_with_the_same_key(monkeypatch, answers, ok, attempts):
    keys = []

    def request(method, url, headers, **_):
        keys.append(headers["Idempotency-Key"])
        code = answers[len(keys) - 1]
        if code is None:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(code, json={"message": "x"})

    monkeypatch.setattr(actions.httpx, "request", request)
    action = Action(method="POST", url="http://testserver/a/{id}")
    result = actions.call_action(action, {"id": "../b"}, "key-1", "a@example.com")
    assert (result.ok, result.attempts, keys) == (ok, attempts, ["key-1"] * attempts)
