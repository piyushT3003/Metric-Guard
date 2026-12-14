"""Optional server-side text generation; credentials never leave this module."""

import json
import os
from urllib.request import Request, urlopen


def free_routes():
    """Free-tier Gemini (and optional Groq) routes shared with the agent."""
    from .agent.providers import routes

    return routes()


def available() -> bool:
    return bool(
        (os.getenv("LLM_API_KEY") and os.getenv("MODEL_NAME")) or free_routes()
    )


def generate(prompt: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "openai")
    key = os.environ.get("LLM_API_KEY")
    model = os.environ.get("MODEL_NAME")
    if (not key or not model) and free_routes():
        from .agent.providers import GeminiClient

        class Quick(GeminiClient):
            TIMEOUT = 11  # the audit function stops after 30 seconds

        chat_body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": 1200}
        try:
            data = Quick(free_routes()[:2]).chat(**chat_body, reasoning_effort="low")
        except RuntimeError as exc:
            if "(400)" not in str(exc):
                raise
            data = Quick(free_routes()[:1]).chat(**chat_body)
        text = data["choices"][0]["message"]["content"] or ""
        return text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    if not key or not model:
        raise ValueError("Configure LLM_API_KEY and MODEL_NAME to enable AI")
    headers = {"Content-Type": "application/json"}
    body: dict[str, object] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    if provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers["Authorization"] = "Bearer " + key
    elif provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        body["max_tokens"] = 800
    else:
        raise ValueError("Unsupported LLM_PROVIDER")
    request = Request(url, data=json.dumps(body).encode(), headers=headers)
    with urlopen(request, timeout=25) as response:
        data = json.load(response)
    if provider == "openai":
        return data["choices"][0]["message"]["content"]
    return "".join(
        block["text"] for block in data["content"] if block["type"] == "text"
    )
