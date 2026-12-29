"""Two model providers behind one small interface: Claude, or any open model served by Ollama."""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Protocol

import httpx


class ModelError(RuntimeError):
    pass


class LLM(Protocol):
    name: str

    def ask(self, system: str, user: str, *, schema: dict | None = None, image: bytes | None = None) -> str: ...


def without_lengths(schema: dict) -> dict:
    """Claude's structured output does not take maxLength. The limits are in the prompt and checked afterwards."""
    fields = {k: {a: b for a, b in v.items() if a != "maxLength"} for k, v in schema["properties"].items()}
    return schema | {"properties": fields}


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
            config["format"] = {"type": "json_schema", "schema": without_lengths(schema)}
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


class Inbox:
    """Hands each prompt to whoever is watching a folder: write reply-N.txt next to prompt-N.txt.
    Lets an assistant such as Claude Code act as the model when there is no API key."""

    def __init__(self, name: str, folder: str):
        self.name, self._dir = name, Path(folder)
        self._dir.mkdir(parents=True, exist_ok=True)

    def ask(self, system, user, *, schema=None, image=None):
        n = len(list(self._dir.glob("prompt-*.txt"))) + 1
        if image:
            (self._dir / f"image-{n}.png").write_bytes(image)
        extra = f"\n\n--- JSON schema\n{json.dumps(schema)}" if schema else ""
        (self._dir / f"prompt-{n}.txt").write_text(f"{system}\n\n---\n{user}{extra}")
        reply = self._dir / f"reply-{n}.txt"
        for _ in range(3600):
            if reply.exists():
                return reply.read_text()
            time.sleep(1)
        raise ModelError(f"no answer to prompt {n} within an hour")


def connect(target: str) -> LLM:
    """`claude-opus-5-6`, `ollama:qwen2.5-coder:7b`, or `inbox:NAME:FOLDER`."""
    if target.startswith("inbox:"):
        _, name, folder = target.split(":", 2)
        return Inbox(name, folder)
    return Ollama(target.removeprefix("ollama:")) if target.startswith("ollama:") else Claude(target)


def parse_json(text: str) -> dict:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value
