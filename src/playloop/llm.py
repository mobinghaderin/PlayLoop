"""Two model providers behind one small interface: Claude, or any open model served by Ollama."""

from __future__ import annotations

import base64
import json
import os
from typing import Protocol

import httpx


class ModelError(RuntimeError):
    pass


class LLM(Protocol):
    name: str

    def ask(self, system: str, user: str, *, schema: dict | None = None, image: bytes | None = None) -> str: ...


class Claude:
    def __init__(self, model: str):
        import anthropic

        self.name, self._client = model, anthropic.Anthropic()

    def ask(self, system, user, *, schema=None, image=None):
        content: list[dict] = [{"type": "text", "text": user}]
        if image:
            source = {"type": "base64", "media_type": "image/png", "data": base64.b64encode(image).decode()}
            content.insert(0, {"type": "image", "source": source})
        config: dict = {"effort": "medium"}
        if schema:
            config["format"] = {"type": "json_schema", "schema": schema}
        reply = self._client.beta.messages.create(
            model=self.name,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_config=config,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if reply.stop_reason != "end_turn":
            raise ModelError(f"{self.name} stopped with {reply.stop_reason}")
        return "".join(b.text for b in reply.content if b.type == "text")


class Ollama:
    def __init__(self, model: str, url: str | None = None):
        self.name = model
        self._url = url or os.environ.get("OLLAMA_URL", "http://localhost:11434")

    def ask(self, system, user, *, schema=None, image=None):
        message: dict = {"role": "user", "content": user}
        if image:
            message["images"] = [base64.b64encode(image).decode()]
        body = {
            "model": self.name,
            "messages": [{"role": "system", "content": system}, message],
            "stream": False,
            "options": {"num_ctx": 8192, "temperature": 0.7 if not image else 0},
        }
        if schema:
            body["format"] = schema
        try:
            r = httpx.post(f"{self._url}/api/chat", json=body, timeout=1200)
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise ModelError(f"ollama: {exc}") from exc
        return r.json()["message"]["content"]


def connect(target: str) -> LLM:
    """`claude-opus-5-6` or `ollama:qwen2.5-coder:7b`."""
    return Ollama(target.removeprefix("ollama:")) if target.startswith("ollama:") else Claude(target)


def parse_json(text: str) -> dict:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value
