"""How good are the checks? Break a working ad in known ways and count what gets caught.

`expect` names the check that should notice. Defects marked human=True are ones no rule here can see;
they are included so the score shows why the review step exists.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import qa
from .build import ROOT, compile_html
from .models import Creative
from .playbook import Playbook, load


@dataclass(frozen=True)
class Defect:
    id: str
    what: str
    expect: str
    creative: Callable[[Creative], Creative] = lambda c: c
    html: Callable[[str], str] = lambda h: h
    human: bool = False


def swap(old: str, new: str) -> Callable[[str], str]:
    def edit(html: str) -> str:
        if old not in html:
            raise AssertionError(f"defect no longer applies: {old[:60]}")
        return html.replace(old, new, 1)

    return edit


def copy(**kw) -> Callable[[Creative], Creative]:
    return lambda c: c.model_copy(update={"concept": c.concept.model_copy(update=kw)})


def level(**kw) -> Callable[[Creative], Creative]:
    return lambda c: c.model_copy(update={"level": c.level.model_copy(update=kw)})


def code(body: str) -> Callable[[Creative], Creative]:
    return lambda c: c.model_copy(update={"hazard_source": "function drawHazard(ctx, w, h, t, danger) {" + body + "}"})


RISE = "ctx.fillStyle='#3af'; ctx.fillRect(0, h*(1-danger*0.6)+Math.sin(t*3)*8, w, h);"
STORE = 'function store() { log("cta"); window.PLNet.store(); }'

DEFECTS = [
    Defect(
        "remote-image",
        "loads an image from a CDN",
        "self_contained",
        html=swap(
            "resize();\n  const boot",
            "new Image().src='https://cdn.example.com/a.png';resize();\n  const boot",
        ),
    ),
    Defect(
        "analytics-beacon",
        "sends a tracking request on win",
        "self_contained",
        html=swap(
            "function finish(result) {",
            "function finish(result) { fetch('https://t.example.com/e?'+result).catch(()=>{});",
        ),
    ),
    Defect(
        "auto-redirect",
        "opens the store when the player loses",
        "no_auto_redirect",
        html=swap("tries++; log(result);", "tries++; log(result); if (result === 'lose') window.PLNet.store();"),
    ),
    Defect(
        "wrong-store-call",
        "uses window.open instead of the network's call",
        "store_button",
        html=swap(STORE, "function store() { window.open('https://play.google.com'); }"),
    ),
    Defect(
        "double-store-call",
        "one tap opens the store twice",
        "store_button",
        html=swap(STORE, "function store() { window.PLNet.store(); window.PLNet.store(); }"),
    ),
    Defect(
        "early-start",
        "starts before the ad is on screen",
        "container",
        html=swap("window.PLNet.start(() => {", "((go) => go())(() => {"),
    ),
    Defect("runs-hidden", "keeps running when the ad is hidden", "container", html=swap("paused = !v;", "")),
    Defect(
        "early-sound",
        "plays a sound on load",
        "silent_start",
        html=swap(
            "resize();\n  const boot",
            "resize(); (()=>{const a=new AudioContext(),o=a.createOscillator();o.connect(a.destination);o.start()})();\n  const boot",
        ),
    ),
    Defect(
        "dead-input",
        "swipes do nothing",
        "playable",
        html=swap("drag = null; trySwap(p, q);", "drag = null;"),
    ),
    Defect(
        "no-retry",
        "the retry button does nothing",
        "lose_and_retry",
        html=swap('function retry() { seed += 1; log("retry"); round(); }', "function retry() {}"),
    ),
    Defect(
        "no-cta",
        "the store button is missing after a win",
        "store_button",
        html=swap('if (win || tries > 1) { if (touched) button("cta"', 'if (win || tries > 1) { if (0) button("cta"'),
    ),
    Defect("tiny-cta", "buttons too small to tap", "layout", html=swap("bh = clamp(m * 0.15, 48, 74)", "bh = 22")),
    Defect(
        "headline-overflow",
        "headline is not fitted to the screen",
        "layout",
        creative=copy(headline="Otto needs you right now"),
        html=swap("size = Math.min(...lines.map((l) => fit(l, size, max)));", "size = 60; lines = [str];"),
    ),
    Defect(
        "landscape-broken",
        "portrait layout used in landscape",
        "layout",
        html=swap("by: H - bh - safe - pad,", "by: 420,"),
    ),
    Defect("banned-claim", "promises free coins", "copy", creative=copy(win_line="Free coins inside!")),
    Defect("impossible", "too hard for a normal player", "difficulty", creative=level(seconds=9.0, goal_count=40)),
    Defect("trivial", "almost impossible to lose", "difficulty", creative=level(seconds=40.0, goal_count=8)),
    Defect(
        "too-heavy",
        "3 MB of padding, over Meta's limit",
        "size",
        html=lambda h: h + "<!--" + "x" * 3_000_000 + "-->",
    ),
    Defect(
        "hazard-static",
        "the threat ignores the danger level",
        "hazard_code",
        creative=code("ctx.fillStyle='#3af'; ctx.fillRect(0, h*0.8+Math.sin(t*3)*8, w, h);"),
    ),
    Defect(
        "hazard-hides-all",
        "the threat covers the whole scene",
        "hazard_code",
        creative=code("ctx.fillStyle='#3af'; ctx.fillRect(0, h*(1-danger*1.6)+Math.sin(t*3)*8, w, h*2);"),
    ),
    Defect(
        "hazard-crash",
        "generated code throws at high danger",
        "hazard_code",
        creative=code(RISE + "if (danger > 0.9) { const a = null; a.x = 1; }"),
    ),
    Defect(
        "hazard-loop",
        "generated code never returns",
        "hazard_code",
        creative=code(RISE + "for (let i = 0; i < 1; ) { t += 1; }"),
    ),
    Defect(
        "hazard-escape",
        "generated code reaches for the page",
        "hazard_code",
        creative=code(RISE + "window.top.location = 'https://example.com';"),
    ),
    Defect(
        "slow-frames",
        "each frame does pointless extra work",
        "speed",
        html=swap(
            "buttons = []; texts = [];",
            "buttons = []; texts = []; for (let i = 0, a = 0; i < 2e6; i++) a += Math.sqrt(i * 1.1) % 3;",
        ),
    ),
    Defect(
        "wrong-story",
        "headline does not match the threat",
        "",
        creative=copy(headline="Catch the thief!"),
        human=True,
    ),
    Defect("typo", "spelling mistake in the headline", "", creative=copy(headline="Svae Otto now!"), human=True),
    Defect(
        "twin-tiles",
        "two tile types look the same",
        "",
        html=swap('["#d3a6ff", "#8443d6"]', '["#7fdcff", "#1787e0"]'),
        human=True,
    ),
    Defect(
        "upside-down",
        "Otto is drawn upside down",
        "",
        html=swap(
            "A.otto(x, u, T, mood); x.restore();",
            "x.translate(0, -u); x.scale(1, -1); A.otto(x, u, T, mood); x.restore();",
        ),
        human=True,
    ),
]


def run_one(job: tuple[str, str, Path]) -> dict:
    """Runs in its own process with its own browser, so defects can be tested side by side."""
    id, creative_json, folder = job
    d = next(x for x in DEFECTS if x.id == id)
    creative = Creative.model_validate_json(creative_json)
    book = load(ROOT / f"playbooks/{creative.playbook}.yaml", Playbook)
    broken = d.creative(creative)
    with qa.chromium() as browser:
        checks = qa.inspect(browser, broken, folder, book, compiler=lambda n: d.html(compile_html(broken, folder, n)))
    failed = {c.id: c.detail for c in checks if not c.ok}
    return {
        "defect": d.id,
        "what": d.what,
        "expect": d.expect,
        "human": d.human,
        "failed": failed,
        "caught": bool(failed),
        "by_expected": d.expect in failed,
    }


def bench(creative: Creative, folder: Path, only: list[str] | None = None, workers: int = 3) -> list[dict]:
    jobs = [(d.id, creative.model_dump_json(), folder) for d in DEFECTS if not only or d.id in only]
    rows = []
    with ProcessPoolExecutor(workers) as pool:
        for row in pool.map(run_one, jobs):
            rows.append(row)
            print(
                f"  {'caught' if row['caught'] else 'missed':7} {row['defect']}: {', '.join(row['failed']) or '-'}",
                flush=True,
            )
    return rows


def write_report(rows: list[dict], clean: list[dict], path: Path) -> None:
    path.write_text(json.dumps({"defects": rows, "clean_runs": clean}, indent=2) + "\n")
