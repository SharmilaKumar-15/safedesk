"""Checks the Claude adapter against a fake server, so no key or money is needed."""

import json

import httpx2
import pytest
from anthropic import Anthropic, DefaultHttpxClient

from app.llm import RunStopped
from app.llm.claude import ClaudeLLM

TOOLS = [{"name": "get_order", "description": "Look up", "input_schema": {"type": "object", "properties": {}}}]


def claude_that_returns(stop_reason: str, content: list[dict], sent: list) -> ClaudeLLM:
    def answer(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-6",
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "content": content,
                "usage": {"input_tokens": 1000, "output_tokens": 100},
            },
        )

    llm = ClaudeLLM.__new__(ClaudeLLM)
    llm.model = "claude-opus-5-6"
    http_client = DefaultHttpxClient(transport=httpx2.MockTransport(answer))
    llm.client = Anthropic(api_key="test", base_url="http://claude.test", http_client=http_client)
    return llm


def test_reply_is_converted_and_saved_unchanged():
    content = [
        {"type": "thinking", "thinking": "", "signature": "abc"},
        {"type": "tool_use", "id": "t1", "name": "get_order", "input": {"order_id": "ORD-1"}},
    ]
    sent = []
    reply = claude_that_returns("tool_use", content, sent).complete("s", [{"role": "user", "content": "hi"}], TOOLS)
    assert reply.tool_requests[0].arguments == {"order_id": "ORD-1"}
    assert reply.content == content  # thinking blocks must go back to the model exactly as they came
    assert reply.cost_usd == pytest.approx(0.006)
    assert sent[0]["tools"] == TOOLS


def test_an_unfinished_reply_never_runs_actions():
    with pytest.raises(RunStopped):
        claude_that_returns("max_tokens", [], []).complete("s", [{"role": "user", "content": "hi"}], TOOLS)
