"""Model providers for the agent loop.

Both providers keep their own message format in the run state and return the
same provider-neutral turn: timeline events, tool calls and a stop reason
("tool_use", "complete", "max_tokens" or "refusal").
"""

import hashlib
import json
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import ClassVar
from urllib.error import HTTPError, URLError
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


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
# Free tiers count quota per model, so a busy model hands the turn to the next one.
GEMINI_MODELS = "gemini-3.8-flash,gemini-flash-lite-latest,gemini-flash-latest"
RETRY_CODES = {404, 408, 429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Route:
    name: str
    url: str
    key: str
    model: str


def gemini_models() -> list[str]:
    raw = os.getenv("GEMINI_MODELS") or os.getenv("GEMINI_MODEL") or GEMINI_MODELS
    models = [m.strip() for m in raw.split(",") if m.strip()]
    if os.getenv("GEMINI_MODEL") and not os.getenv("GEMINI_MODELS"):
        models += [m for m in GEMINI_MODELS.split(",") if m not in models]
    return models


def routes() -> list[Route]:
    found = []
    if key := os.getenv("GEMINI_API_KEY"):
        found += [Route("gemini", GEMINI_URL, key, m) for m in gemini_models()]
    if key := os.getenv("GROQ_API_KEY"):
        found.append(
            Route(
                "groq", GROQ_URL, key, os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
            )
        )
    return found


def _for_route(route: Route, messages: list) -> list:
    """Drop bookkeeping keys, and Gemini-only thought signatures for other hosts."""
    out = []
    for m in messages:
        m = {k: v for k, v in m.items() if not k.startswith("_")}
        if route.name != "gemini" and m.get("tool_calls"):
            m["tool_calls"] = [
                {k: v for k, v in c.items() if k != "extra_content"}
                for c in m["tool_calls"]
            ]
        out.append(m)
    return out


class GeminiClient:
    """OpenAI-compatible Chat Completions with free-tier fallbacks and a reply cache.

    Each route is tried in order: Gemini models first, then Groq when a key is
    set. Identical requests (such as the bundled sample run) are answered from
    memory for as long as the function instance stays warm.
    """

    CACHE: ClassVar[OrderedDict[str, dict]] = OrderedDict()
    CACHE_SIZE: ClassVar[int] = 64
    TIMEOUT: ClassVar[float] = 120

    def __init__(self, route_list: list[Route]):
        if not route_list:
            raise RuntimeError("No model key is configured")
        self.routes = route_list

    @classmethod
    def _post(cls, route: Route, body: dict) -> dict:
        request = Request(
            route.url,
            data=json.dumps(body).encode(),
            headers={
                "Authorization": "Bearer " + route.key,
                "Content-Type": "application/json",
                "User-Agent": "MetricGuard-Agent",
            },
        )
        with urlopen(request, timeout=cls.TIMEOUT) as response:  # fixed https hosts
            return json.loads(response.read())

    def chat(self, **body) -> dict:
        key = hashlib.sha256(
            json.dumps(
                [[r.name, r.model] for r in self.routes] + [body], sort_keys=True
            ).encode()
        ).hexdigest()
        if key in self.CACHE:
            self.CACHE.move_to_end(key)
            return json.loads(json.dumps(self.CACHE[key]))
        failures: list[int | str] = []
        for route in self.routes:
            payload = {
                **body,
                "model": route.model,
                "messages": _for_route(route, body["messages"]),
            }
            try:
                data = self._post(route, payload)
            except HTTPError as exc:
                failures.append(exc.code)
                if exc.code in RETRY_CODES:
                    continue
                try:
                    detail = json.loads(exc.read()).get("error", {}).get("message", "")
                except Exception:  # noqa: BLE001 - the body is only extra detail
                    detail = ""
                raise RuntimeError(
                    f"Upstream error from {route.name} {route.model} ({exc.code}): {str(detail)[:400]}"
                ) from exc
            except (URLError, TimeoutError) as exc:
                failures.append(type(exc).__name__)
                continue
            data["_route"] = f"{route.name}:{route.model}"
            self.CACHE[key] = data
            while len(self.CACHE) > self.CACHE_SIZE:
                self.CACHE.popitem(last=False)
            return json.loads(json.dumps(data))
        kind = "RateLimit" if 429 in failures else "Upstream"
        raise RuntimeError(f"{kind} error from every model route: {failures}")


class Gemini:
    name = "gemini"

    @staticmethod
    def model() -> str:
        return gemini_models()[0]

    @staticmethod
    def client():
        return GeminiClient(routes())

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
                **({"_route": data["_route"]} if data.get("_route") else {}),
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
