"""The QA bot. It opens the exact file that would be uploaded, inside a fake ad container, and plays it
with real pointer events: once to win, once doing nothing, on several screens and for every network.

Time runs on Playwright's virtual clock, so a 20 second round takes a few seconds and runs are repeatable.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Error, Page, sync_playwright

from . import hazard
from .build import ENGINE, NETWORKS, compile_html
from .models import Check, Creative, Level, Network
from .playbook import Playbook

PORTRAIT, LANDSCAPE = (390, 844), (844, 390)
SCREENS = [(320, 568), PORTRAIT, LANDSCAPE, (768, 1024), (1024, 768)]

# Stand-ins for what each network injects. They record click-outs and control visibility.
MOCK = """
window.__calls = []; window.__tones = 0;
window.open = (...a) => { __calls.push('window.open'); return null; };
window.addEventListener('pl-store', () => __calls.push('pl-store'));
window.FbPlayableAd = { onCTAClick: () => __calls.push('FbPlayableAd.onCTAClick') };
window.ExitApi = { exit: () => __calls.push('ExitApi.exit') };
(() => {
  const l = {}; let state = 'loading', view = false;
  const fire = (e, v) => (l[e] || []).forEach((f) => f(v));
  window.mraid = { getState: () => state, isViewable: () => view, open: () => __calls.push('mraid.open'), addEventListener: (e, f) => (l[e] = l[e] || []).push(f), removeEventListener() {} };
  window.__container = { ready: () => { state = 'default'; fire('ready'); }, view: (v) => { view = v; fire('viewableChange', v); } };
  const start = AudioScheduledSourceNode.prototype.start;
  AudioScheduledSourceNode.prototype.start = function (...a) { window.__tones++; return start.apply(this, a); };
})();
"""


@contextmanager
def chromium():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("PLAYLOOP_CHROMIUM") or None)
        try:
            yield browser
        finally:
            browser.close()


class Session:
    """One ad open in one fake container."""

    def __init__(self, browser: Browser, html: str, network: Network, size=PORTRAIT, virtual=True):
        self.network, self.errors, self.requests = network, [], []
        self.page: Page = browser.new_page(viewport={"width": size[0], "height": size[1]})
        self.virtual = virtual
        if virtual:
            self.page.clock.install()
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on(
            "console",
            lambda m: self.errors.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text else None,
        )
        self.page.add_init_script(MOCK)

        def route(r):
            if r.request.url == "https://ad.test/":
                return r.fulfill(body=html, content_type="text/html")
            if r.request.url in NETWORKS[network].allowed_urls:
                return r.fulfill(body="", content_type="text/javascript")
            self.requests.append(r.request.url)
            return r.abort()

        self.page.route("**/*", route)
        self.page.goto("https://ad.test/", wait_until="load")
        self.page.evaluate("document.fonts.ready.then(() => 1)")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.page.close()

    def run(self, ms: int):
        self.page.clock.run_for(ms) if self.virtual else self.page.wait_for_timeout(ms)

    def show(self):
        self.page.evaluate("__container.ready(); __container.view(true)")
        self.run(100)

    def get(self, expr: str):
        return self.page.evaluate(expr)

    @property
    def state(self) -> str:
        return self.get("window.__pl ? __pl.state : 'missing'")

    @property
    def calls(self) -> list[str]:
        return self.get("__calls")

    def button(self, name: str) -> dict | None:
        return next((b for b in self.get("__pl.buttons") if b["id"] == name), None)

    def tap(self, name: str) -> bool:
        b = self.button(name)
        if b:
            self.page.mouse.click(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
            self.run(60)
        return bool(b)

    def swipe(self):
        """Drag the hinted tile the way a thumb would."""
        m, b = self.get("__pl.hint()"), self.get("__pl.board")
        at = lambda p: (b["x"] + (p[1] + 0.5) * b["cell"], b["y"] + (p[0] + 0.5) * b["cell"])  # noqa: E731
        self.page.mouse.move(*at(m["a"]))
        self.page.mouse.down()
        self.page.mouse.move(*at(m["b"]), steps=3)
        self.page.mouse.up()

    def play(self, limit: int = 45) -> str:
        for _ in range(limit * 4):
            if self.state != "play":
                break
            if not self.get("__pl.busy"):
                self.swipe()
            self.run(250)
        return self.state


def simulate(browser: Browser, level: Level, games: int = 300, seed: int = 1) -> dict:
    page = browser.new_page()
    try:
        page.add_script_tag(content=(ENGINE / "core.js").read_text())
        return page.evaluate("([l, o]) => PLCore.simulate(l, o)", [level.model_dump(), {"games": games, "seed": seed}])
    finally:
        page.close()


def tune(browser: Browser, level: Level, band: tuple[float, float]) -> tuple[Level, dict]:
    """Bisect the timer until casual players win about as often as the playbook asks."""
    lo, hi, target = 8.0, 40.0, sum(band) / 2
    best = level
    for _ in range(9):
        best = level.model_copy(update={"seconds": round((lo + hi) / 2, 2)})
        rate = simulate(browser, best)["win_rate"]
        if abs(rate - target) < 0.02:
            break
        lo, hi = (best.seconds, hi) if rate < target else (lo, best.seconds)
    # Report on fresh seeds, not the ones the timer was fitted to.
    return best, simulate(browser, best, games=600, seed=900_001)


def layout_problems(s: Session, size) -> list[str]:
    w, h = size
    out = []
    boxes = [(t["id"], t) for t in s.get("__pl.texts") if t["id"] != "cheer"] + [
        (b["id"], b) for b in s.get("__pl.buttons")
    ]
    if s.state == "play":
        boxes.append(("board", s.get("__pl.board")))
    for name, b in boxes:
        if b["x"] < 0 or b["y"] < 0 or b["x"] + b["w"] > w + 1 or b["y"] + b["h"] > h + 1:
            out.append(f"{name} runs off a {w}x{h} screen")
        if b.get("size", 99) < 12:
            out.append(f"{name} text is {b['size']:.0f}px on {w}x{h}")
    out += [f"{b['id']} button is only {b['h']:.0f}px high on {w}x{h}" for b in s.get("__pl.buttons") if b["h"] < 40]
    return out


def flat(png: bytes) -> bool:
    """True when a screenshot is close to a single colour."""
    from PIL import Image

    px = list(Image.open(io.BytesIO(png)).convert("L").resize((48, 48)).getdata())
    mean = sum(px) / len(px)
    return (sum((p - mean) ** 2 for p in px) / len(px)) ** 0.5 < 8


Compile = Callable[[Network], str]


def inspect(
    browser: Browser,
    creative: Creative,
    folder: Path,
    book: Playbook,
    *,
    compiler: Compile | None = None,
    shots: Path | None = None,
) -> list[Check]:
    """Run every check. `compiler` lets the defect benchmark hand in a sabotaged build."""
    compiled: dict[str, str] = {}

    def page_for(network: Network) -> str:
        if network not in compiled:
            compiled[network] = compiler(network) if compiler else compile_html(creative, folder, network)
        return compiled[network]

    checks: list[Check] = []

    def add(id: str, problems: list[str], good: str):
        checks.append(Check(id=id, ok=not problems, detail="; ".join(dict.fromkeys(problems))[:600] or good))

    # --- without running it ------------------------------------------------------------------
    c = creative.concept
    copy = {k: getattr(c, k) for k in ("headline", "fail_line", "win_line", "cta")}
    add(
        "copy",
        [f"{k}: {p}" for k, v in copy.items() for p in book.banned_in(v)]
        + [f"{k} is over {book.limits[k]} characters" for k, v in copy.items() if len(v) > book.limits[k]],
        "no uncleared claims, all lines within limits",
    )
    sizes = {n: len(page_for(n).encode()) for n in NETWORKS}
    for n, spec in NETWORKS.items():
        if spec.zipped:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("index.html", page_for(n))
            sizes[n] = buf.tell()
    add(
        "size",
        [f"{n} is {sizes[n] / 1e6:.1f} MB, over its limit" for n in sizes if sizes[n] > NETWORKS[n].cap],
        f"largest package is {max(sizes.values()) / 1000:.0f} kB",
    )
    add(
        "hazard_code",
        hazard.check(browser, creative.hazard_source),
        "safe, grows with danger, leaves the hero visible",
    )
    if not checks[-1].ok:
        return checks  # Code that fails its own gate is never opened in the page: it could hang or do harm there.
    odds = simulate(browser, creative.level, games=600, seed=900_001)
    lo, hi = book.win_rate
    add(
        "difficulty",
        []
        if lo - 0.07 <= odds["win_rate"] <= hi + 0.07
        else [f"casual players win {odds['win_rate']:.0%}, target is {lo:.0%} to {hi:.0%}"],
        f"simulated casual players win {odds['win_rate']:.0%} in about {odds['mean_seconds']:.0f}s",
    )

    errors: list[str] = []
    requests: list[str] = []
    early: list[str] = []

    # --- a player who wins (portrait) --------------------------------------------------------
    play, cta, visual = [], [], []
    try:
        with Session(browser, page_for("web"), "web") as s:
            s.show()
            s.run(1400)
            hook = s.page.screenshot()
            if flat(hook):
                visual.append("the opening screen is close to a single colour")
            if shots:
                shots.mkdir(parents=True, exist_ok=True)
                (shots / "hook.png").write_bytes(hook)
            if s.state != "play":
                play.append(f"not playable after 1.5s (state: {s.state})")
            before = s.get("__pl.got") if s.state == "play" else 0
            s.swipe()
            s.run(900)
            if s.get("__pl.got") <= before:
                play.append("the hinted swipe did not collect any goal tile")
            if shots:
                (shots / "play.png").write_bytes(s.page.screenshot())
            end = s.play()
            if end != "win":  # the bot is quick, so one loss is bad luck and two are a problem
                s.run(1500)
                s.tap("retry")
                end = s.play()
            if end != "win":
                play.append(f"the bot could not win (ended in: {end})")
            early += s.calls
            s.run(1500)
            if shots:
                (shots / "win.png").write_bytes(s.page.screenshot())
            if not s.tap("cta"):
                cta.append("no store button after winning")
            errors += s.errors
            requests += s.requests
    except Error as exc:
        play.append(f"the page stopped responding: {str(exc).splitlines()[0]}")
    add("playable", play, "a bot using real swipes can win")

    # --- a player who does nothing (landscape) -----------------------------------------------
    idle, audio = [], []
    try:
        with Session(browser, page_for("web"), "web", LANDSCAPE) as s:
            s.show()
            for _ in range(24):
                s.run(2000)
                if s.state != "play":
                    break
            if s.state != "lose":
                idle.append(f"doing nothing should lose, but the state is {s.state}")
            s.run(1500)
            if shots:
                (shots / "lose.png").write_bytes(s.page.screenshot())
            if s.button("cta"):
                idle.append("a store button appears before the player has touched anything")
            if s.get("__pl.audio") != "none" or s.get("__tones"):
                audio.append("sound starts before the first touch")
            early += s.calls
            if not s.tap("retry") or s.state != "play":
                idle.append("the player cannot try again")
            errors += s.errors
            requests += s.requests
    except Error as exc:
        idle.append(f"the page stopped responding: {str(exc).splitlines()[0]}")
    add("lose_and_retry", idle, "idle players lose and can retry")
    add("silent_start", audio, "silent until the first touch")
    add(
        "no_auto_redirect",
        [f"{e} was called without a tap" for e in early],
        "the store never opens on its own",
    )

    # --- every screen ------------------------------------------------------------------------
    layout = []
    for size in SCREENS:
        with Session(browser, page_for("web"), "web", size) as s:
            s.show()
            s.run(1000)
            layout += layout_problems(s, size)
            for _ in range(24):
                if s.state != "play":
                    break
                s.run(2000)
            s.run(1500)
            layout += layout_problems(s, size)
            errors += s.errors
    add("layout", layout, f"everything fits on {len(SCREENS)} screens, portrait and landscape")
    add("visible", visual, "the opening screen renders")

    # --- every network's own container -------------------------------------------------------
    gate = []
    for network in [n for n in NETWORKS if n != "web"]:
        want = NETWORKS[network].call
        with Session(browser, page_for(network), network) as s:
            s.run(500)
            if want.startswith("mraid"):
                if s.state not in ("boot", "missing"):
                    gate.append(f"{network}: starts before the container is ready")
                s.page.evaluate("__container.ready()")
                s.run(500)
                if s.state != "boot":
                    gate.append(f"{network}: starts before the ad is visible")
            s.show()
            s.run(800)
            if want.startswith("mraid"):
                s.page.evaluate("__container.view(false)")
                a = s.get("__pl.time")
                s.run(1000)
                if s.get("__pl.time") - a > 0.1:
                    gate.append(f"{network}: keeps running while hidden")
                s.page.evaluate("__container.view(true)")
            s.swipe()
            for _ in range(30):
                s.run(2000)
                if s.state != "play":
                    break
            s.run(1500)
            tapped = s.tap("cta")
            if not tapped or s.calls != [want]:
                cta.append(f"{network}: expected one {want} call, got {s.calls or 'none'}")
            errors += s.errors
            requests += s.requests
    add("container", gate, "waits until visible, pauses when hidden")
    add("store_button", cta, "opens the store with each network's own call")

    # --- speed, on the real clock and a slowed-down CPU ------------------------------------------------------------
    with Session(browser, page_for("web"), "web", virtual=False) as s:
        # Slow the CPU down four times: test machines are much faster than the phones ads run on.
        s.page.context.new_cdp_session(s.page).send("Emulation.setCPUThrottlingRate", {"rate": 4})
        s.show()
        s.run(1500)
        frames = sorted(s.get("__pl.frames") or [0])
        p95 = frames[int(len(frames) * 0.95)]
    add(
        "speed",
        [f"95th percentile frame costs {p95:.0f} ms"] if p95 > 16 else [],
        f"95th percentile frame costs {p95:.1f} ms",
    )

    static = re.findall(r"""(?:src|href)\s*=\s*["'](https?://[^"']+)""", page_for("web"))
    add("self_contained", [f"requests {u}" for u in requests + static], "no network requests")
    add("no_errors", errors, "no script errors")
    return checks
