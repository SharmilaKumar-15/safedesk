"""Real model: Claude, through the official Anthropic SDK."""

from anthropic import Anthropic

from app.config import settings
from app.llm.base import LLMReply, RunStopped, ToolRequest

# US dollars per million tokens: (input, output). Check the current price list before relying on these.
PRICES = {
    "claude-opus-5-6": (4.00, 20.00),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
DEFAULT_PRICE = PRICES["claude-opus-5-6"]


def cost_in_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = PRICES.get(model, DEFAULT_PRICE)
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


class ClaudeLLM:
    def __init__(self) -> None:
        # The SDK already retries rate limits and server errors.
        self.client = Anthropic(api_key=settings.anthropic_api_key or None, timeout=60, max_retries=2)
        self.model = settings.llm_model

    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        options = {}
        if "haiku" not in self.model:
            # If a safety filter declines by mistake, let the API retry on a backup model.
            options = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=8000,
            system=system,
            messages=messages,
            tools=tools,
            output_config={"effort": "medium"},
            **options,
        )
        # Only "tool_use" means the tool calls are complete and safe to run.
        if response.stop_reason not in ("tool_use", "end_turn"):
            raise RunStopped(f"The model stopped early: {response.stop_reason}")

        usage = response.usage
        return LLMReply(
            text="\n".join(block.text for block in response.content if block.type == "text"),
            content=[block.to_dict() for block in response.content],
            tool_requests=[
                ToolRequest(block.id, block.name, block.input) for block in response.content if block.type == "tool_use"
            ],
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=cost_in_usd(response.model, usage.input_tokens, usage.output_tokens),
            model=response.model,
        )
