"""Build the public demo page (docs/) from a run folder and a benchmark result."""

from __future__ import annotations

import html
import io
import json
from pathlib import Path

from . import pipeline
from .build import ENGINE, compile_html, data_uri, js


def facts(creative, report: dict) -> dict[str, str]:
    p, out = creative.provenance, {}
    if "concept" in p:
        out["Concept"] = p["concept"]["by"]
    if "hazard" in p:
        h = p["hazard"]
        out["Animation code"] = (
            f"{h['by']}, passed on attempt {h['attempts']}"
            if h["accepted"]
            else f"{h['by']} failed {h['attempts']} times, so a library effect was used"
        )
    if p.get("background", {}).get("seed") is not None:
        out["Backdrop"] = p["background"]["by"].split("/")[-1]
    checks = report["checks"]
    out["Bot"] = f"{sum(c['ok'] for c in checks)} of {len(checks)} checks passed"
    b = report.get("blind_test") or {}
    if "understood" in b:
        out["Blind test"] = (
            "danger recognised from one frame"
            if b["understood"]
            else f"not recognised: the model answered “{b['answer']}”"
        )
    return out


def numbers(bench: dict) -> str:
    rows = bench["defects"]
    rule, human = [r for r in rows if not r["human"]], [r for r in rows if r["human"]]
    caught, slipped = sum(r["caught"] for r in rule), [r["what"] for r in human if not r["caught"]]
    cells = "".join(
        f"<tr><td>{html.escape(r['what'].capitalize())}</td><td>{'Caught' if r['caught'] else 'Missed'}</td></tr>"
        for r in rows
    )
    return (
        f"<p>I broke a working ad in {len(rows)} different ways and ran the checks on each. They caught {caught} of the {len(rule)} "
        f"technical defects. Of the {len(human)} creative mistakes, {len(slipped)} got through. That is why a person has the last word.</p>"
        "<p>I wrote both the defects and the checks, so this shows the checks work on known problems. It does not predict how they do on unknown ones.</p>"
        f"<table><thead><tr><th>Planted defect</th><th>Result</th></tr></thead><tbody>{cells}</tbody></table>"
    )


def build(run: Path, bench: Path, out: Path, first: str = "") -> int:
    from PIL import Image

    (out / "play").mkdir(parents=True, exist_ok=True)
    ads = []
    for folder in pipeline.folders(run):
        report = json.loads((folder / "qa.json").read_text())
        if not report["passed"]:
            continue
        c = pipeline.load(folder)
        (out / "play" / f"{c.id}.html").write_text(compile_html(c, folder, "web"))
        shot = folder / "shots/hook.png"  # not committed; without it the published thumbnail stays
        if shot.exists():
            im = Image.open(io.BytesIO(shot.read_bytes())).convert("RGB").crop((0, 0, 390, 390))
            im.save(out / "play" / f"{c.id}.webp", quality=82)
        ads.append(
            {"id": c.id, "name": c.concept.headline, "hypothesis": c.concept.hypothesis, "facts": facts(c, report)}
        )
    ads.sort(key=lambda a: a["id"] != first)
    page = (Path(__file__).parent / "site.html").read_text()
    font = data_uri((ENGINE / "fonts/lilita-one-latin-400-normal.woff2").read_bytes(), "font/woff2")
    for key, value in {"FONT": font, "ADS": js(ads), "NUMBERS": numbers(json.loads(bench.read_text()))}.items():
        page = page.replace("{{" + key + "}}", value)
    (out / "index.html").write_text(page)
    (out / ".nojekyll").touch()
    return len(ads)
