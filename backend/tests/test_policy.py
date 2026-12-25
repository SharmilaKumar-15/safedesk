import pytest

from app.policy import decide


@pytest.mark.parametrize(
    ("mode", "amount", "used_today", "expected"),
    [
        ("allow", 9999, 0, "allow"),
        ("block", 1, 0, "block"),
        ("ask", 500, 0, "allow"),
        ("ask", 500.01, 0, "ask"),
        ("ask", 200, 300, "allow"),
        ("ask", 200, 301, "ask"),
    ],
)
def test_rules(mode, amount, used_today, expected):
    assert decide(mode, {"amount": amount}, "amount", 500, used_today).outcome == expected


@pytest.mark.parametrize("amount", [None, "100", True, -5, float("nan"), float("inf")])
def test_strange_amounts_always_go_to_a_person(amount):
    assert decide("ask", {"amount": amount}, "amount", 500).outcome == "ask"


def test_ask_without_a_limit_always_asks():
    assert decide("ask", {}).outcome == "ask"
