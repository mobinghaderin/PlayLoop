from pathlib import Path

import pytest

from playloop import playbook, qa
from playloop.build import ROOT
from playloop.models import Concept, Creative, Level, Palette

COPY = dict(
    threat="rising water",
    setting="a flooding boathouse",
    hypothesis="Water at chin height is understood without words.",
    headline="Save Otto!",
    fail_line="So close! One more go?",
    win_line="You saved him!",
    cta="Play now",
    goal_tile="drop",
    background_prompt="a wooden boathouse at night",
    hazard_brief="Blue water rises in waves.",
    sky_top="#16285e",
    sky_bottom="#5b8fd9",
    accent="#0f1c4a",
    panel="#1d2f6f",
)


@pytest.fixture
def concept() -> Concept:
    return Concept(**COPY)


@pytest.fixture
def creative(concept) -> Creative:
    return Creative(
        id="rising-water",
        playbook="crisis-rescue",
        concept=concept,
        level=Level(goal_count=18, seconds=14.0),
        palette=Palette(**{k: COPY[k] for k in ("sky_top", "sky_bottom", "accent", "panel")}),
        hazard_source=(ROOT / "hazards/flood.js").read_text(),
    )


@pytest.fixture
def book() -> playbook.Playbook:
    return playbook.load(ROOT / "playbooks/crisis-rescue.yaml", playbook.Playbook)


@pytest.fixture(scope="session")
def browser():
    with qa.chromium() as b:
        yield b


class Scripted:
    """A model that replies from a list and remembers what it was asked."""

    name = "scripted"

    def __init__(self, *replies: str):
        self.replies, self.asked = list(replies), []

    def ask(self, system, user, *, schema=None, image=None):
        self.asked.append(user)
        return self.replies.pop(0)


@pytest.fixture
def scripted():
    return Scripted


@pytest.fixture
def tmp_book(tmp_path) -> Path:
    path = tmp_path / "book.yaml"
    path.write_text((ROOT / "playbooks/crisis-rescue.yaml").read_text())
    return path
