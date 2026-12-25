"""The safety rules. Plain code decides what the agent may do, never the AI model.

This file has no database or network calls, so every rule is easy to read and test.
"""

import math
from dataclasses import dataclass

ALLOW = "allow"
ASK = "ask"
BLOCK = "block"


@dataclass(frozen=True)
class Decision:
    outcome: str
    reason: str


def decide(
    mode: str,
    arguments: dict,
    limit_field: str | None = None,
    limit_value: float | None = None,
    used_today: float = 0,
) -> Decision:
    """Decide whether an action runs now, waits for a person, or never runs.

    `used_today` is what this customer already received from the same action without approval.
    Counting it stops someone from splitting one large refund into many small ones.
    """
    if mode == BLOCK:
        return Decision(BLOCK, "This action is blocked for the agent")
    if mode == ALLOW:
        return Decision(ALLOW, "This action is always allowed")
    if not limit_field or limit_value is None:
        return Decision(ASK, "This action always needs approval")

    amount = _as_amount(arguments.get(limit_field))
    if amount is None:
        return Decision(ASK, f"The {limit_field} is missing or is not a valid amount")

    total = amount + used_today
    if total <= limit_value:
        return Decision(ALLOW, f"The {limit_field} {total:g} is within the automatic limit of {limit_value:g}")
    if used_today:
        return Decision(ASK, f"The {limit_field} today would reach {total:g}, above the limit of {limit_value:g}")
    return Decision(ASK, f"The {limit_field} {amount:g} is above the automatic limit of {limit_value:g}")


def _as_amount(value: object) -> float | None:
    """Return a safe, non-negative number, or None when the value cannot be trusted."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)
