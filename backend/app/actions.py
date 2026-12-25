"""Calls a business's API when an action runs."""

import time
from dataclasses import dataclass
from string import Formatter
from urllib.parse import quote

import httpx
from jsonschema import Draft202012Validator

from app.config import settings
from app.models import Action
from app.security import decrypt, is_allowed_url


@dataclass
class ActionResult:
    ok: bool
    data: dict
    attempts: int


def argument_errors(schema: dict, arguments: dict) -> str | None:
    """Check the model's inputs against the action's schema."""
    error = next(iter(Draft202012Validator(schema).iter_errors(arguments)), None)
    return error.message if error else None


def url_fields(url: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(url) if name}


def call_action(action: Action, arguments: dict, idempotency_key: str, customer_email: str) -> ActionResult:
    """Call the API, and try again only when the failure looks temporary.

    Every attempt sends the same Idempotency-Key, so a refund that succeeded but whose
    response was lost is not paid twice.
    """
    if not is_allowed_url(action.url):
        return ActionResult(False, {"message": "This action's address is not allowed."}, 0)

    in_url = url_fields(action.url)
    url = action.url.format(**{name: quote(str(arguments.get(name, "")), safe="") for name in in_url})
    rest = {name: value for name, value in arguments.items() if name not in in_url}
    headers = {
        "Idempotency-Key": idempotency_key,
        # The customer comes from the conversation, never from the model, so the model cannot pick someone else.
        "X-Customer-Email": customer_email,
    }
    if action.encrypted_auth:
        headers["Authorization"] = decrypt(action.encrypted_auth)

    for attempt in range(1, settings.action_attempts + 1):
        response = _send(action.method, url, rest, headers)
        if response is not None and response.status_code < 500 and response.status_code != 429:
            return ActionResult(response.is_success, _body(response), attempt)
        if attempt < settings.action_attempts:
            time.sleep(0.5 * 2 ** (attempt - 1))

    message = "The system did not respond, so we cannot confirm that this was done. Our team needs to check it."
    return ActionResult(False, {"message": message}, settings.action_attempts)


def _send(method: str, url: str, rest: dict, headers: dict) -> httpx.Response | None:
    """Send one request. Returns None when there was no usable response."""
    body = {"params": rest} if method == "GET" else {"json": rest}
    try:
        return httpx.request(
            method, url, headers=headers, timeout=settings.action_timeout_seconds, follow_redirects=False, **body
        )
    except httpx.TransportError:
        return None


def _body(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = None
    if isinstance(data, dict):
        return data
    return {"message": f"The system answered with status {response.status_code}."}
