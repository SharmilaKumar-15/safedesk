from app.config import settings
from app.llm.base import LLM, LLMReply, RunStopped, ToolRequest

__all__ = ["LLM", "LLMReply", "RunStopped", "ToolRequest", "create_llm"]


def create_llm() -> LLM:
    """Pick the model from the settings."""
    if settings.llm_provider == "claude":
        from app.llm.claude import ClaudeLLM

        return ClaudeLLM()
    from app.llm.demo import DemoLLM

    return DemoLLM()
