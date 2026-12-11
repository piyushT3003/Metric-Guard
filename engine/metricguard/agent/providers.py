"""Model providers for the agent loop.

Both providers keep their own message format in the run state and return the
same provider-neutral turn: timeline events, tool calls and a stop reason
("tool_use", "complete", "max_tokens" or "refusal").
"""

import json
import os
from dataclasses import dataclass, field
from urllib.error import HTTPError
from urllib.request import Request, urlopen

NAMES = ("anthropic", "gemini")


@dataclass
class Turn:
    stop: str
    calls: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)


def default() -> str | None:
    """The provider live runs use: AGENT_PROVIDER, else whichever key is set."""
    chosen = os.getenv("AGENT_PROVIDER", "").strip().lower()
    keys = {"anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}
    if chosen in keys:
        return chosen if os.getenv(keys[chosen]) else None
    return next((name for name in NAMES if os.getenv(keys[name])), None)


class Anthropic:
    name = "anthropic"

    @staticmethod
    def model() -> str:
        return os.getenv("AGENT_MODEL") or "claude-opus-5-5"

    @staticmethod
    def client():
        import anthropic

        return anthropic.Anthropic(max_retries=2, timeout=280)

    def turn(self, client, system: str, tools: list[dict], messages: list) -> Turn:
        response = client.beta.messages.create(
            model=self.model(),
            max_tokens=16000,
            system=system,
            tools=tools,
            messages=messages,
            thinking={"type": "adaptive", "display": "summarized"},
            output_config={"effort": os.getenv("AGENT_EFFORT", "medium")},
            cache_control={"type": "ephemeral"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        content = response.model_dump(mode="json", exclude_none=True)["content"]
        messages.append({"role": "assistant", "content": content})
        turn = Turn(
            {
                "tool_use": "tool_use",
                "refusal": "refusal",
                "max_tokens": "max_tokens",
            }.get(response.stop_reason, "complete")
        )
        for block in content:
            if block.get("type") == "thinking" and block.get("thinking"):
                turn.events.append({"kind": "thinking", "text": block["thinking"]})
            elif block.get("type") == "text" and block.get("text", "").strip():
                turn.events.append({"kind": "say", "text": block["text"]})
            elif block.get("type") == "tool_use":
                turn.calls.append(
                    {
                        "id": block["id"],
                        "name": block["name"],
                        "input": block.get("input") or {},
                    }
                )
        return turn

    @staticmethod
    def add_results(messages: list, results: list[dict]) -> None:
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": r["id"],
                        "content": r["content"],
                        **({"is_error": True} if r["is_error"] else {}),
                    }
                    for r in results
                ],
            }
        )


class GeminiClient:
    """Minimal client for the Gemini API's OpenAI-compatible Chat Completions endpoint."""

    url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

    def __init__(self, key: str):
        self.key = key

    def chat(self, **body) -> dict:
        request = Request(
            self.url,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json",
                "User-Agent": "MetricGuard-Agent",
            },
        )
        try:
            with urlopen(request, timeout=280) as response:  # fixed https host
                return json.loads(response.read())
        except HTTPError as exc:
            kind = "RateLimit" if exc.code == 429 else "Upstream"
            try:
                detail = json.loads(exc.read()).get("error", {}).get("message", "")
            except Exception:  # noqa: BLE001 - the body is only extra detail
                detail = ""
            raise RuntimeError(
                f"{kind} error from Gemini ({exc.code}): {str(detail)[:400]}"
            ) from exc


class Gemini:
    name = "gemini"

    @staticmethod
    def model() -> str:
        return os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"

    @staticmethod
    def client():
        return GeminiClient(os.environ["GEMINI_API_KEY"])

    def turn(self, client, system: str, tools: list[dict], messages: list) -> Turn:
        functions = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["input_schema"],
                },
            }
            for t in tools
        ]
        data = client.chat(
            model=self.model(),
            messages=[{"role": "system", "content": system}, *messages],
            tools=functions,
            tool_choice="auto",
            max_tokens=16000,
        )
        choice = data["choices"][0]
        message = choice.get("message") or {}
        # Tool calls are stored exactly as returned, so Gemini's thought
        # signatures (extra_content) travel back with them on the next turn.
        raw_calls = message.get("tool_calls") or []
        messages.append(
            {
                "role": "assistant",
                "content": message.get("content") or "",
                **({"tool_calls": raw_calls} if raw_calls else {}),
            }
        )
        finish = choice.get("finish_reason")
        turn = Turn(
            "tool_use"
            if raw_calls
            else {"length": "max_tokens", "content_filter": "refusal"}.get(
                finish, "complete"
            )
        )
        if (message.get("reasoning_content") or "").strip():
            turn.events.append(
                {"kind": "thinking", "text": message["reasoning_content"]}
            )
        if (message.get("content") or "").strip():
            turn.events.append({"kind": "say", "text": message["content"]})
        for call in raw_calls:
            fn = call.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            turn.calls.append(
                {
                    "id": call["id"],
                    "name": fn.get("name", ""),
                    "input": args if isinstance(args, dict) else {},
                }
            )
        return turn

    @staticmethod
    def add_results(messages: list, results: list[dict]) -> None:
        for r in results:
            content = r["content"]
            if r["is_error"]:
                content = "Tool error: " + content
            messages.append(
                {"role": "tool", "tool_call_id": r["id"], "content": content}
            )


def get(name: str):
    if name == "anthropic":
        return Anthropic()
    if name == "gemini":
        return Gemini()
    raise ValueError("Unknown model provider")
