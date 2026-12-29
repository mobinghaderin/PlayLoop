"""Brief + playbook -> concepts. The model proposes; code decides what is allowed through."""

from __future__ import annotations

import re

from pydantic import ValidationError

from .llm import LLM, parse_json
from .models import HEX, Concept
from .playbook import Brief, Playbook

SYSTEM = """You write concepts for interactive match-3 ads, following a creative strategist's playbook.
The hero is always Otto, an otter in a yellow raincoat and hat. He stands on a crate in the middle of the scene.
The player matches tiles (shell, starfish, leaf, drop, gem) to push a rising danger back.
Write short, warm, natural copy. Reply with JSON only."""


def _luminance(color: str) -> float:
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def problems(c: Concept, book: Playbook, used: list[str]) -> list[str]:
    out = []
    for field, limit in book.limits.items():
        text = getattr(c, field)
        if not text.strip():
            out.append(f"{field} is empty")
        if len(text) > limit:
            out.append(f"{field} is {len(text)} characters, the limit is {limit}")
        out += [f"{field} uses a phrase that is not cleared: {p}" for p in book.banned_in(text)]
        if not text.isascii():
            out.append(f"{field} must use plain ASCII characters (no emoji)")
    for field in ("sky_top", "sky_bottom", "accent", "panel"):
        if not HEX.match(getattr(c, field)):
            out.append(f"{field} must be a colour like #1d2f6f")
    if HEX.match(c.panel) and _luminance(c.panel) > 0.3:
        out.append("panel must be a dark colour so the tiles stand out")
    words = set(re.findall(r"[a-z]+", c.threat.lower())) - {"rising", "the", "a", "falling", "growing"}
    for old in used:
        if words & set(re.findall(r"[a-z]+", old.lower())):
            out.append(f"threat '{c.threat}' is too close to '{old}', which is already used")
    if len(c.threat.split()) > 3:
        out.append("threat must be 1 to 3 words")
    return out


def empty_place(prompt: str) -> str:
    """Drop any clause that mentions someone: image models draw what is named, even after "no"."""
    clauses = re.split(r"(?<=[.,;])\s+", prompt)
    who = re.compile(r"\b(otto|otters?|people|persons?|m[ae]n|wom[ae]n|child(ren)?|characters?|animals?|text)\b", re.I)
    return " ".join(c for c in clauses if not who.search(c)).strip(" ,;") or "a quiet harbour by a lighthouse"


def schema(limits: dict[str, int]) -> dict:
    s = Concept.model_json_schema()
    s["required"] = list(s["properties"])
    for field, limit in limits.items():
        s["properties"][field]["maxLength"] = limit
    return s


def propose(llm: LLM, brief: Brief, book: Playbook, used: list[str], attempts: int = 4) -> tuple[Concept, int]:
    """One concept at a time, so each sees what is taken. Returns it with the number of attempts used."""
    lines = [
        f"Game: {brief.game}. {brief.about}",
        f"Audience: {brief.audience}",
        f"Goal: {brief.goal}",
        f"\nPlaybook: {book.summary}",
        *[f"- {s}" for s in book.structure + book.rules],
    ]
    if book.lessons:
        lines += ["\nLessons from reviewers. Follow them:", *[f"- {s}" for s in book.lessons]]
    limits = ", ".join(f"{k} {v}" for k, v in book.limits.items())
    lines.append(f"\nMaximum characters: {limits}.")
    if used:
        lines.append("Threats already used, so pick something different: " + "; ".join(used))
    lines.append("\nWrite one concept.")
    prompt, feedback, last = "\n".join(lines), "", ""
    for n in range(1, attempts + 1):
        last = llm.ask(SYSTEM, prompt + feedback, schema=schema(book.limits))
        try:
            concept = Concept.model_validate(parse_json(last))
            issues = problems(concept, book, used)
        except (ValueError, ValidationError) as exc:
            issues = [str(exc)[:600]]
        if not issues:
            return concept.model_copy(update={"background_prompt": empty_place(concept.background_prompt)}), n
        feedback = "\n\nYour last answer was:\n" + last + "\nFix these problems:\n- " + "\n- ".join(issues)
    raise ValueError(f"no valid concept after {attempts} attempts: {issues}")
