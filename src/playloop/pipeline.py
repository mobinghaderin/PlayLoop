"""brief -> concept -> code + art -> tuned level -> build -> QA -> blind test. Everything lands in one
folder per creative, so a run can be inspected, resumed or edited by hand at any step."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

from playwright.sync_api import Browser

from . import concepts, hazard, images, judge, qa
from .build import ROOT, compile_html
from .llm import LLM
from .models import TILE_INDEX, Creative, Level, Palette
from .playbook import Brief, Playbook

FALLBACKS = {
    "fire": "fire",
    "lava": "fire",
    "ice": "freeze",
    "snow": "freeze",
    "frost": "freeze",
    "freez": "freeze",
}


def library_hazard(threat: str) -> tuple[str, str]:
    name = next((v for k, v in FALLBACKS.items() if k in threat.lower()), "flood")
    return name, (ROOT / "hazards" / f"{name}.js").read_text()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:32]


def save(creative: Creative, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "creative.json").write_text(creative.model_dump_json(indent=2) + "\n")


def load(folder: Path) -> Creative:
    return Creative.model_validate_json((folder / "creative.json").read_text())


def folders(run: Path) -> list[Path]:
    return sorted(p.parent for p in run.glob("*/creative.json"))


def make(
    browser: Browser,
    llm: LLM,
    coder: LLM,
    painter: images.Painter | None,
    brief: Brief,
    book: Playbook,
    used: list[str],
    run: Path,
    seed: int,
) -> Creative:
    concept, tries = concepts.propose(llm, brief, book, used)
    folder = run / slug(concept.threat)
    folder.mkdir(parents=True, exist_ok=True)
    print(f"  concept: {concept.threat} / {concept.headline!r} ({tries} attempt(s))", flush=True)

    colours = f"sky {concept.sky_top} to {concept.sky_bottom}"
    code, history = hazard.write(coder, browser, concept.threat, concept.hazard_brief, colours)
    (folder / "hazard-attempts.json").write_text(json.dumps(history, indent=2) + "\n")
    source = {"by": coder.name, "attempts": len(history), "accepted": code is not None}
    if code is None:
        name, code = library_hazard(concept.threat)
        source["fallback"] = name
    print(f"  hazard code: {source}", flush=True)

    level = Level(goal_kind=TILE_INDEX[concept.goal_tile], goal_count=18, seed=random.Random(seed).randrange(1, 10**6))
    level, odds = qa.tune(browser, level, book.win_rate)
    print(f"  level: {level.seconds}s, simulated win rate {odds['win_rate']:.0%}", flush=True)
    creative = Creative(
        id=folder.name,
        playbook=book.name,
        concept=concept,
        level=level,
        palette=Palette(
            sky_top=concept.sky_top, sky_bottom=concept.sky_bottom, accent=concept.accent, panel=concept.panel
        ),
        hazard_source=code,
        provenance={
            "concept": {"by": llm.name, "attempts": tries},
            "hazard": source,
            "background": {"by": "code"},
            "simulated": odds,
        },
    )
    if painter:
        paint(painter, creative, folder, seed)
    print(f"  background: {creative.provenance['background']}", flush=True)
    save(creative, folder)
    return creative


def paint(painter: images.Painter, creative: Creative, folder: Path, seed: int) -> None:
    for k in range(3):
        image = painter.paint(creative.concept.background_prompt, seed + k)
        if images.usable(image):
            images.save(image, folder / "background.webp")
            creative.background = "background.webp"
            creative.provenance["background"] = {"by": painter.name, "seed": seed + k}
            return


def test(browser: Browser, folder: Path, book: Playbook, viewer: LLM | None, others: list[str]) -> dict:
    creative = load(folder)
    checks = qa.inspect(browser, creative, folder, book, shots=folder / "shots")
    report: dict = {
        "passed": all(c.ok for c in checks if c.blocking),
        "checks": [c.model_dump() for c in checks],
    }
    if viewer:
        try:
            threat = creative.concept.threat
            report["blind_test"] = judge.comprehension(viewer, (folder / "shots/hook.png").read_bytes(), threat, others)
        except (ValueError, RuntimeError) as exc:
            report["blind_test"] = {"error": str(exc)[:200]}
    (folder / "qa.json").write_text(json.dumps(report, indent=2) + "\n")
    (folder / "preview.html").write_text(compile_html(creative, folder, "web"))
    return report
