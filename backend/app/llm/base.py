"""The shape every AI model must follow. The agent only knows this file, so models are easy to swap."""

from dataclasses import dataclass, field
from typing import Protocol


class RunStopped(Exception):
    """The run cannot continue and trying again would not help."""


@dataclass
class ToolRequest:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMReply:
    text: str
    content: list[dict]  # saved to the transcript exactly as the model returned it
    tool_requests: list[ToolRequest] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0
    model: str = ""


class LLM(Protocol):
    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply: ...
