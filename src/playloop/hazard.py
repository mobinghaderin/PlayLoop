"""Generated code. A model writes the threat's animation as one canvas function; this module
decides whether that function is safe to ship and actually behaves like a rising danger.

Two gates, in order:
1. Static: an allowlist of identifiers. The function can reach Math and its own arguments. Anything
   else (window, fetch, eval, document) is refused before it runs.
2. Behaviour: the function runs in a Web Worker with a time limit, and its pixels are measured.
"""

from __future__ import annotations

import re

from playwright.sync_api import Browser

from .llm import LLM

SYSTEM = """You write one JavaScript function that draws an animated danger on a 2D canvas for a cartoon mobile ad.

function drawHazard(ctx, w, h, t, danger)
- w, h: size of the scene in pixels. (0,0) is the top left.
- t: time in seconds. Use it for motion.
- danger: 0 to 1. The threat must clearly grow as danger grows.
It is called every frame, on top of the scene. Do not clear the canvas or paint a full background.

Rules
- Use only ctx, Math and your own local variables. No Math.random: use Math.sin of an index for variety.
- The hero stands in the centre with his face at 43% to 60% of the height. At danger 0.4 the threat stays low or at the
  edges, so his face is visible. The top 20% of the scene stays mostly clear for the headline.
- At danger 1 the threat covers roughly half of the scene but never fully hides his face.
- Bold, readable cartoon shapes: layered fills, a lighter edge, some small moving particles.
- Under 60 lines. Return only the code, with no explanation."""

ALLOWED = set(
    "Math ctx w h t danger drawHazard function const let var return if else for of in break continue true false "
    "null undefined new Array Number Infinity NaN switch case default".split()
)
BLOCKED_PROPS = {
    "constructor",
    "prototype",
    "__proto__",
    "canvas",
    "random",
    "drawImage",
    "getImageData",
    "call",
    "apply",
}


def extract(text: str) -> str:
    fenced = re.search(r"```(?:\w+)?\s*\n(.*?)```", text, re.S)
    code = (fenced.group(1) if fenced else text).strip()
    start = code.find("function drawHazard")
    return code[start:] if start >= 0 else code


def static_problems(code: str) -> list[str]:
    if not code.startswith("function drawHazard"):
        return ["the answer must be a single function named drawHazard"]
    if len(code) > 8000:
        return ["the function is longer than 8000 characters"]
    if "`" in code or "\\" in code:
        return ["do not use template strings or escape sequences; join strings with +"]
    bare = re.sub(r"/\*.*?\*/|//[^\n]*", " ", code, flags=re.S)
    if re.search(r"\[\s*[\"']", bare) and re.search(r"[\w\])]\s*\[\s*[\"']", bare):
        return ["do not index objects with strings"]
    bare = re.sub(r"\"[^\"\n]*\"|'[^'\n]*'", '""', bare)
    out = []
    props = set(re.findall(r"(?<!\.)\.\s*([A-Za-z_$][\w$]*)", bare))
    out += [f"'.{p}' is not allowed" for p in sorted(props & BLOCKED_PROPS)]
    free = re.sub(r"(?<!\.)\.\s*[A-Za-z_$][\w$]*", " ", bare)  # drop property reads, keep ...spread
    declared = set(re.findall(r"\b(?:const|let|var|function)\s+([A-Za-z_$][\w$]*)", free))
    for group in re.findall(r"\b(?:const|let|var)\s*[\[{]([^\]}=]*)[\]}]", free):
        declared |= set(re.findall(r"[A-Za-z_$][\w$]*", group))
    for group in re.findall(r"(?:const|let|var)\s+([^;\n]*)", free):
        declared |= set(re.findall(r"(?:^|,)\s*([A-Za-z_$][\w$]*)\s*=(?!=)", group))
    for group in re.findall(r"\(([\w$\s,\[\]{}]*)\)\s*(?:=>|\{)", free):
        declared |= set(re.findall(r"[A-Za-z_$][\w$]*", group))
    declared |= set(re.findall(r"\b([A-Za-z_$][\w$]*)\s*=>", free))
    # A name only counts as local if it does not shadow something dangerous by accident.
    keys = set(re.findall(r"[{,]\s*([A-Za-z_$][\w$]*)\s*:", free))
    names = set(re.findall(r"(?<![\w$])[A-Za-z_$][\w$]*", free)) - keys
    unknown = names - ALLOWED - (declared - FORBIDDEN)
    out += [f"'{n}' is not available; use only ctx, Math and local variables" for n in sorted(unknown)]
    return out


FORBIDDEN = set(
    "window self globalThis document fetch eval Function XMLHttpRequest WebSocket importScripts import "
    "postMessage location navigator localStorage this mraid setTimeout setInterval Worker".split()
)

PROBE = """
async ({code, sizes}) => {
  const body = `
    const drawHazard = (function(){ ${code}\\n return drawHazard })();
    const run = (w, h, t, d) => {
      const c = new OffscreenCanvas(w, h), x = c.getContext('2d', {willReadFrequently: true});
      let depth = 0, low = 0; const s = x.save.bind(x), r = x.restore.bind(x);
      x.save = () => { depth++; s(); }; x.restore = () => { depth--; low = Math.min(low, depth); r(); };
      const t0 = performance.now(); drawHazard(x, w, h, t, d); const ms = performance.now() - t0;
      return {px: x.getImageData(0, 0, w, h).data, ms, depth, low};
    };
    const box = (p, w, h, x0, y0, x1, y1) => {
      let a = 0, n = 0;
      for (let y = Math.floor(h*y0); y < h*y1; y += 2) for (let x = Math.floor(w*x0); x < w*x1; x += 2) { a += p[(y*w+x)*4+3]; n++; }
      return a / n / 255;
    };
    const diff = (a, b) => { let n = 0; for (let i = 0; i < a.length; i += 16) if (Math.abs(a[i]-b[i]) + Math.abs(a[i+1]-b[i+1]) + Math.abs(a[i+3]-b[i+3]) > 24) n++; return n / (a.length / 16); };
    const out = [];
    for (const [w, h] of ${JSON.stringify(sizes)}) {
      const at = {}; let ms = 0, depth = 0, low = 0;
      for (const d of [0.05, 0.4, 0.7, 1]) for (const t of [0.5, 1.7, 9.3]) { const r = run(w, h, t, d); at[d + '/' + t] = r.px; ms = ms + r.ms / 12; depth = Math.max(depth, Math.abs(r.depth)); low = Math.min(low, r.low); }
      const mean = (d, ...b) => [0.5, 1.7, 9.3].reduce((s, t) => s + box(at[d + '/' + t], w, h, ...b), 0) / 3;
      out.push({ size: w + 'x' + h, cover: [0.05, 0.4, 0.7, 1].map((d) => mean(d, 0, 0, 1, 1)), face: mean(0.4, 0.38, 0.43, 0.62, 0.6), end: mean(1, 0.38, 0.43, 0.62, 0.6), top: mean(1, 0.1, 0, 0.9, 0.2),
        motion: diff(at['0.7/0.5'], at['0.7/1.7']), flicker: diff(run(w, h, 1.7, 0.7).px, at['0.7/1.7']), ms, depth, low });
    }
    postMessage({out});`;
  const url = URL.createObjectURL(new Blob([body], {type: 'text/javascript'}));
  return await new Promise((ok) => {
    const w = new Worker(url), stop = setTimeout(() => { w.terminate(); ok({error: 'took longer than 8 seconds, probably an endless loop'}); }, 8000);
    w.onmessage = (e) => { clearTimeout(stop); w.terminate(); ok(e.data); };
    w.onerror = (e) => { clearTimeout(stop); w.terminate(); e.preventDefault(); ok({error: e.message}); };
  });
}
"""


def measure(browser: Browser, code: str) -> dict:
    page = browser.new_page()
    try:
        page.route("**/*", lambda r: r.abort())
        return page.evaluate(PROBE, {"code": code, "sizes": [[390, 430], [450, 390]]})
    finally:
        page.close()


def behaviour_problems(result: dict) -> list[str]:
    if "error" in result:
        return [f"it crashed: {result['error']}"]
    out = []
    for r in result["out"]:
        lo, _, _, hi = r["cover"]
        where = f"at {r['size']}"
        if hi - lo < 0.15:
            out.append(f"{where} the threat barely grows: it covers {lo:.0%} at danger 0.05 and {hi:.0%} at danger 1")
        if hi > 0.85:
            out.append(f"{where} it hides {hi:.0%} of the scene at danger 1; keep it under 85%")
        if r["face"] > 0.45:
            out.append(f"{where} it hides the hero's face at danger 0.4 ({r['face']:.0%} covered)")
        if r["end"] > 0.8:
            out.append(
                f"{where} it swallows the hero's face at danger 1 ({r['end']:.0%} covered); stop just short of it"
            )
        if r["top"] > 0.45:
            out.append(f"{where} it hides the headline at danger 1 ({r['top']:.0%} of the top band covered)")
        if r["motion"] < 0.01:
            out.append(f"{where} it does not move over time; use t")
        if r["flicker"] > 0.001:
            out.append(f"{where} it draws something different for the same inputs, which flickers")
        if r["ms"] > 6:
            out.append(f"{where} one frame takes {r['ms']:.1f} ms; keep it under 6")
        if r["depth"] or r["low"] < 0:
            out.append("every ctx.save() needs exactly one ctx.restore()")
    return list(dict.fromkeys(out))


def check(browser: Browser, code: str) -> list[str]:
    return static_problems(code) or behaviour_problems(measure(browser, code))


def write(
    llm: LLM, browser: Browser, threat: str, brief: str, colours: str, attempts: int = 4
) -> tuple[str | None, list[dict]]:
    """Generate, test, and feed failures back. Returns the first version that passes, and the full history."""
    prompt = f"Threat: {threat}\nHow it looks and moves: {brief}\nScene colours, so contrast with them: {colours}"
    history, feedback = [], ""
    for _ in range(attempts):
        code = extract(llm.ask(SYSTEM, prompt + feedback))
        issues = check(browser, code)
        history.append({"code": code, "problems": issues})
        if not issues:
            return code, history
        feedback = f"\n\nYour last version:\n{code}\n\nIt failed these tests:\n- " + "\n- ".join(issues[:6])
        feedback += "\nReturn the corrected full function."
    return None, history
