from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import Field

from .models import Strict


class Playbook(Strict):
    name: str
    summary: str
    structure: list[str]
    rules: list[str]
    limits: dict[str, int]
    banned: list[str] = []
    win_rate: tuple[float, float] = (0.45, 0.65)
    lessons: list[str] = []

    def banned_in(self, text: str) -> list[str]:
        return [p for p in self.banned if re.search(p, text, re.I)]


class Brief(Strict):
    game: str
    about: str
    audience: str
    goal: str
    variants: int = Field(4, ge=1, le=12)


def load(path: Path, kind: type[Strict]):
    return kind.model_validate(yaml.safe_load(path.read_text()))


def add_lesson(path: Path, lesson: str) -> bool:
    """Append one rule under `lessons:` and leave the strategist's comments alone."""
    lesson = " ".join(lesson.split())
    if lesson in load(path, Playbook).lessons:
        return False
    text = path.read_text()
    item = "  - " + yaml.safe_dump(lesson, default_style='"', width=10_000).strip() + "\n"
    if re.search(r"^lessons: \[\]\s*$", text, re.M):
        text = re.sub(r"^lessons: \[\]\s*$", lambda _: "lessons:\n" + item, text, count=1, flags=re.M)
    else:
        text = text.rstrip() + "\n" + item
    path.write_text(text)
    load(path, Playbook)
    return True
