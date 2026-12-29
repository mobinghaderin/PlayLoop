from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import defects, images, pipeline, qa, review, site
from .build import ROOT
from .llm import connect
from .playbook import Brief, Playbook, add_lesson, load

DEFAULT_MODEL = "claude-opus-5-6"
SHELF = ["rising water", "fire", "ice", "swarm of bees", "sandstorm", "lava", "thorny vines", "ghosts"]


def main() -> None:
    p = argparse.ArgumentParser(prog="playloop", description="Brief to playable ad.")
    p.add_argument("--playbook", type=Path, default=ROOT / "playbooks/crisis-rescue.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="generate creatives from a brief")
    m.add_argument("--brief", type=Path, default=ROOT / "playbooks/brief.example.yaml")
    m.add_argument("--model", default=DEFAULT_MODEL, help="writes concepts; claude-... or ollama:...")
    m.add_argument("--coder", help="writes the hazard code (default: same as --model)")
    m.add_argument("--images", action="store_true", help="paint backdrops with a local diffusion model")
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("run", type=Path)
    pa = sub.add_parser("paint", help="paint backdrops for creatives that have none")
    pa.add_argument("--seed", type=int, default=1)
    pa.add_argument("run", type=Path)
    t = sub.add_parser("test", help="run the QA bot, and the blind test if a vision model is given")
    t.add_argument("--viewer", help="vision model for the blind test")
    t.add_argument("run", type=Path)
    r = sub.add_parser("review", help="open the review page")
    r.add_argument("--port", type=int, default=8000)
    r.add_argument("run", type=Path)
    e = sub.add_parser("export", help="package approved creatives for every network")
    e.add_argument("--out", type=Path, default=Path("export"))
    e.add_argument("run", type=Path)
    le = sub.add_parser("learn", help="add a rule to the playbook")
    le.add_argument("lesson")
    d = sub.add_parser("bench", help="measure how many planted defects the checks catch")
    d.add_argument("--only", nargs="*")
    d.add_argument("--workers", type=int, default=3)
    d.add_argument("--out", type=Path, default=Path("bench.json"))
    d.add_argument("creative", type=Path)
    s = sub.add_parser("site", help="build the public demo page")
    s.add_argument("--first", default="", help="creative to open with")
    s.add_argument("--bench", type=Path, default=ROOT / "examples/bench.json")
    s.add_argument("--out", type=Path, default=ROOT / "docs")
    s.add_argument("run", type=Path)
    a = p.parse_args()
    book = load(a.playbook, Playbook)

    if a.cmd == "learn":
        print("added" if add_lesson(a.playbook, a.lesson) else "already there")
    elif a.cmd == "review":
        import uvicorn

        uvicorn.run(review.app(a.run, a.playbook), port=a.port)
    elif a.cmd == "export":
        files = review.export(a.run, a.out)
        print("\n".join(map(str, files)) or "nothing is approved yet")
    elif a.cmd == "site":
        print(f"{site.build(a.run, a.bench, a.out, a.first)} playable ads published to {a.out}")
    elif a.cmd == "make":
        brief = load(a.brief, Brief)
        llm = connect(a.model)
        coder = connect(a.coder) if a.coder else llm
        painter = images.Painter() if a.images else None
        used = [pipeline.load(f).concept.threat for f in pipeline.folders(a.run)]
        with qa.chromium() as browser:
            for i in range(brief.variants):
                print(f"[{i + 1}/{brief.variants}]", flush=True)
                try:
                    c = pipeline.make(browser, llm, coder, painter, brief, book, used, a.run, a.seed * 1000 + i * 10)
                    used.append(c.concept.threat)
                except ValueError as exc:
                    print(f"  skipped: {exc}", flush=True)
    elif a.cmd == "paint":
        painter = images.Painter()
        for i, f in enumerate(pipeline.folders(a.run)):
            creative = pipeline.load(f)
            if not creative.background:
                pipeline.paint(painter, creative, f, a.seed * 1000 + i * 10)
                pipeline.save(creative, f)
                print(f"{f.name}: {creative.provenance['background']}", flush=True)
    elif a.cmd == "test":
        viewer = connect(a.viewer) if a.viewer else None
        found = pipeline.folders(a.run)
        threats = [pipeline.load(f).concept.threat for f in found]
        ok = True
        with qa.chromium() as browser:
            for f, threat in zip(found, threats, strict=True):
                others = [x for x in dict.fromkeys([*threats, *SHELF]) if x != threat]
                report = pipeline.test(browser, f, book, viewer, others)
                ok &= report["passed"]
                bad = [c for c in report["checks"] if not c["ok"]]
                print(f"{f.name}: {'passed' if report['passed'] else 'FAILED'}", flush=True)
                for c in bad:
                    print(f"  {c['id']}: {c['detail']}")
                if "blind_test" in report:
                    print(f"  blind test: {json.dumps(report['blind_test'])}")
        raise SystemExit(0 if ok else 1)
    elif a.cmd == "bench":
        with qa.chromium() as browser:
            creative = pipeline.load(a.creative)
            clean = [c.model_dump() for c in qa.inspect(browser, creative, a.creative, book)]
            print("clean build:", "passes" if all(c["ok"] for c in clean) else [c for c in clean if not c["ok"]])
        rows = defects.bench(creative, a.creative, a.only, a.workers)
        defects.write_report(rows, clean, a.out)
        rule = [r for r in rows if not r["human"]]
        print(f"caught {sum(r['caught'] for r in rule)}/{len(rule)} rule-checkable defects")


if __name__ == "__main__":
    main()
