"""The contracts between pipeline stages. Everything a model writes is parsed into one of these."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Network = Literal["web", "applovin", "unity", "meta", "google"]
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Level(Strict):
    cols: int = 6
    rows: int = 6
    kinds: int = 5
    goal_kind: int = Field(3, ge=0, le=4)
    goal_count: int = Field(16, ge=6, le=60)
    start_danger: float = Field(0.4, ge=0.1, le=0.7)
    seconds: float = Field(18, ge=8, le=40)
    relief: float = Field(0.03, ge=0.005, le=0.08)
    seed: int = 7


class Palette(Strict):
    sky_top: str
    sky_bottom: str
    accent: str
    panel: str
    ink: str = "#1b1f3b"

    @field_validator("*")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not HEX.match(v):
            raise ValueError("colours must be #rrggbb")
        return v


class Concept(Strict):
    """What the concept model writes. Small on purpose: numbers that need testing are not its job."""

    threat: str = Field(description="the danger as a short noun phrase of 1 to 3 words, e.g. 'rising lava'")
    setting: str = Field(description="where it happens, up to 8 words")
    hypothesis: str = Field(description="what this variant tests and why players might react, one sentence")
    headline: str = Field(description="on screen from the first frame, up to 24 characters")
    fail_line: str = Field(description="shown when the player loses, up to 28 characters")
    win_line: str = Field(description="shown when the player wins, up to 28 characters")
    cta: str = Field(description="store button, up to 14 characters")
    goal_tile: Literal["shell", "starfish", "leaf", "drop", "gem"]
    background_prompt: str = Field(description="the empty location for an image model, places and light only")
    hazard_brief: str = Field(description="how the threat looks and moves as danger rises, one or two sentences")
    sky_top: str = Field(description="#rrggbb")
    sky_bottom: str = Field(description="#rrggbb")
    accent: str = Field(description="#rrggbb")
    panel: str = Field(description="dark colour behind the board, #rrggbb")


class Creative(Strict):
    """A fully resolved creative: everything the engine needs, plus where each part came from."""

    id: str
    playbook: str
    concept: Concept
    level: Level
    palette: Palette
    hazard_source: str
    background: str | None = None  # path relative to the creative's folder
    provenance: dict = Field(default_factory=dict)

    def engine_spec(self) -> dict:
        c = self.concept
        return {
            "id": self.id,
            "headline": c.headline,
            "fail_line": c.fail_line,
            "win_line": c.win_line,
            "cta": c.cta,
            "level": self.level.model_dump(),
            "palette": self.palette.model_dump(),
        }


class Check(Strict):
    id: str
    ok: bool
    detail: str
    blocking: bool = True


class Decision(Strict):
    creative: str
    build_sha256: str
    verdict: Literal["approve", "reject", "changes"]
    tags: list[str] = []
    note: str = ""
    reviewer: str
    at: str


TILE_INDEX = {"shell": 0, "starfish": 1, "leaf": 2, "drop": 3, "gem": 4}
