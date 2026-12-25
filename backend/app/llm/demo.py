"""Demo model: simple rules that act like an AI model, so the project runs with no API key.

It returns the same data shapes as Claude. Everything around it (queue, safety rules, approvals,
audit log) works exactly as it does with the real model.
"""

import json
import re
import uuid

from app.knowledge import words
from app.llm.base import LLMReply, ToolRequest
from app.llm.claude import cost_in_usd

# Words customers use, mapped to the verb at the start of an action name.
SAME_MEANING = {
    "return": "refund",
    "money": "refund",
    "move": "reschedule",
    "change": "reschedule",
    "postpone": "reschedule",
}


class DemoLLM:
    def complete(self, system: str, messages: list[dict], tools: list[dict]) -> LLMReply:
        question, history, results = _read(messages)
        content = self._next_step(question, history, results, tools)

        input_tokens = len(json.dumps([system, messages, tools])) // 4
        output_tokens = len(json.dumps(content)) // 4
        return LLMReply(
            text="\n".join(block["text"] for block in content if block["type"] == "text"),
            content=content,
            tool_requests=[
                ToolRequest(block["id"], block["name"], block["input"])
                for block in content
                if block["type"] == "tool_use"
            ],
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_in_usd("demo", input_tokens, output_tokens),
            model="demo",
        )

    def _next_step(self, question: str, history: str, results: list[dict], tools: list[dict]) -> list[dict]:
        tool = _pick_tool(question, tools)
        if tool is None:
            return _say(_answer_from_knowledge(question))

        last = results[-1] if results else None
        if last and (last["name"] == tool["name"] or last["failed"]):
            return _say(last["message"])

        arguments, missing = _fill(tool, question, history, results)
        if not missing:
            return _call(tool, arguments)

        # Something is missing (for example the amount), so look it up first.
        if not results:
            for lookup in (t for t in tools if t["name"].startswith("get_")):
                lookup_arguments, lookup_missing = _fill(lookup, question, history, results)
                if not lookup_missing:
                    return _call(lookup, lookup_arguments)
        needed = " and ".join(name.replace("_", " ") for name in missing)
        return _say(f"I can help with that. Could you share the {needed}?")


def _read(messages: list[dict]) -> tuple[str, str, list[dict]]:
    """Return the latest customer message, all customer text, and the action results so far."""
    customer_texts, names, results = [], {}, []
    for message in messages:
        if isinstance(message["content"], str):
            if message["role"] == "user":
                customer_texts.append(message["content"])
            continue
        for block in message["content"]:
            if block["type"] == "tool_use":
                names[block["id"]] = block["name"]
            if block["type"] == "tool_result":
                data = json.loads(block["content"])
                results.append(
                    {
                        "name": names[block["tool_use_id"]],
                        "failed": block.get("is_error", False),
                        "message": data.get("message", "That is done."),
                        "data": data,
                    }
                )
    return customer_texts[-1], "\n".join(reversed(customer_texts)), results


def _pick_tool(question: str, tools: list[dict]) -> dict | None:
    """Pick the action the customer asks for. Without a clear request, answer from the documents instead."""
    message = question.split("<customer_message>")[-1]
    has_id = bool(re.search(r"[A-Z]{3}-\d+", message))
    is_request = bool(re.search(r"\b(please|i want|i need|i would like)\b", message.lower()))
    if not has_id and not is_request:
        return None

    said = set(words(message))
    said |= {SAME_MEANING[word] for word in said if word in SAME_MEANING}
    for tool in tools:
        verb, *nouns = tool["name"].split("_")
        # "refund" matches refund_order. "late checkout" matches request_late_checkout.
        if verb in said or (len(nouns) > 1 and set(nouns) <= said):
            return tool
    return next((tool for tool in tools if tool["name"].startswith("get_")), None) if has_id else None


def _fill(tool: dict, question: str, history: str, results: list[dict]) -> tuple[dict, list[str]]:
    """Fill the action's inputs from earlier results and from what the customer wrote."""
    schema, arguments = tool["input_schema"], {}
    message = question.split("<customer_message>")[-1].split("</customer_message>")[0].strip()
    for name, rule in schema["properties"].items():
        if "pattern" in rule:
            found = re.search(rule["pattern"].strip("^$"), message) or re.search(rule["pattern"].strip("^$"), history)
            if found:
                arguments[name] = found.group()
        elif rule["type"] == "number":
            known = next((r["data"][name] for r in results if name in r["data"]), None)
            if known is not None:
                arguments[name] = known
        elif name == "reason":
            arguments[name] = message[:200]
    return arguments, [name for name in schema.get("required", []) if name not in arguments]


def _answer_from_knowledge(question: str) -> str:
    found = re.search(r"<document[^>]*>\n(.*?)\n</document>", question, re.DOTALL)
    if found:
        return found.group(1)
    return (
        "I could not find that in our help articles. Could you ask in a different way, or share your reference number?"
    )


def _say(text: str) -> list[dict]:
    return [{"type": "text", "text": text}]


def _call(tool: dict, arguments: dict) -> list[dict]:
    return [{"type": "tool_use", "id": f"demo_{uuid.uuid4().hex[:12]}", "name": tool["name"], "input": arguments}]
