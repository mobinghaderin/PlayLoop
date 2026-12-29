import json

import pytest
from conftest import COPY

from playloop import concepts, hazard, playbook
from playloop.build import ROOT

BRIEF = playbook.load(ROOT / "playbooks/brief.example.yaml", playbook.Brief)
FLOOD = (ROOT / "hazards/flood.js").read_text()


def test_concept_is_repaired_from_specific_feedback(book, scripted):
    bad = json.dumps(COPY | {"win_line": "Free coins inside!", "panel": "#ffffff"})
    llm = scripted("not json", bad, json.dumps(COPY))
    concept, attempts = concepts.propose(llm, BRIEF, book, [])
    assert (concept.headline, attempts) == ("Save Otto!", 3)
    assert "not cleared" in llm.asked[2] and "dark colour" in llm.asked[2]


def test_backdrops_never_name_a_character():
    prompt = "A snowy pier at night, warm lamps, no people or animals. Otto stands on a crate."
    assert concepts.empty_place(prompt) == "A snowy pier at night, warm lamps"


def test_repeated_threat_is_refused(book, scripted):
    llm = scripted(*[json.dumps(COPY)] * 2)
    with pytest.raises(ValueError, match="too close to 'icy water'"):
        concepts.propose(llm, BRIEF, book, ["icy water"], attempts=2)


def test_reviewer_lessons_reach_the_next_prompt(tmp_book, scripted):
    assert playbook.add_lesson(tmp_book, 'Say "Otto" in the headline: people remember names')
    assert not playbook.add_lesson(tmp_book, 'Say "Otto" in the headline: people remember names')
    playbook.add_lesson(tmp_book, "Keep the threat below his face")
    assert "# A playbook is" in tmp_book.read_text()  # the strategist's comments survive
    llm = scripted(json.dumps(COPY))
    concepts.propose(llm, BRIEF, playbook.load(tmp_book, playbook.Playbook), [])
    assert "people remember names" in llm.asked[0] and "below his face" in llm.asked[0]


@pytest.mark.parametrize("name", ["flood", "fire", "freeze"])
def test_library_hazards_pass_both_gates(browser, name):
    assert hazard.check(browser, (ROOT / f"hazards/{name}.js").read_text()) == []


@pytest.mark.parametrize(
    "body",
    [
        "fetch('https://x.example')",
        "window.top.location = 'x'",
        "ctx.canvas.ownerDocument.title = 'x'",
        "ctx['can' + 'vas']",
        "(() => 1).constructor('return 1')()",
        "const window = 1; window",
        "eval('1')",
        "this.x = 1",
        "ctx.fillStyle = `${t}`",
        "Math.random()",
        "import('x')",
    ],
)
def test_static_gate_refuses_escapes(body):
    assert hazard.static_problems(f"function drawHazard(ctx, w, h, t, danger) {{ {body} }}")


def test_code_is_repaired_then_accepted(browser, scripted):
    still = "function drawHazard(ctx, w, h, t, danger) { ctx.fillRect(0, h * 0.8, w, h); }"
    llm = scripted(f"Here you go:\n```js\n{still}\n```", FLOOD)
    code, history = hazard.write(llm, browser, "water", "rises", "blue")
    assert code == FLOOD.strip()
    assert "barely grows" in llm.asked[1] and "does not move" in llm.asked[1]
    assert [bool(h["problems"]) for h in history] == [True, False]


def test_endless_loop_is_stopped(browser):
    loop = "function drawHazard(ctx, w, h, t, danger) { for (let i = 0; i < 1; ) { t += 1; } }"
    assert "endless loop" in hazard.check(browser, loop)[0]


def test_blind_test_options_give_nothing_away():
    import io

    from PIL import Image

    from playloop.judge import comprehension

    class Viewer:
        name = "stub"

        def ask(self, system, ask, **_):
            self.asked = ask
            return '{"danger": "Sea Tides", "what_happens": "x", "looks_broken": "no"}'

    frame = io.BytesIO()
    Image.new("RGB", (8, 8)).save(frame, "PNG")
    result = comprehension(Viewer(), frame.getvalue(), "Sea Tides", ["Fire", "fire", "Water Drops", "ice"])
    assert result["options"] == ["fire", "ice", "nothing dangerous", "sea tides"]
    assert result["understood"]
