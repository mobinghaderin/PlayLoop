"""Human review. Nothing is exported without an approval, and an approval belongs to one exact build:
change a single byte and the creative needs to be reviewed again."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from . import pipeline
from .build import NETWORKS, fingerprint, package
from .models import Decision
from .playbook import add_lesson

TAGS = ["threat unclear", "off-brand", "copy", "too hard", "too easy", "looks wrong", "love the hook"]


def decisions(run: Path) -> dict[str, Decision]:
    """Latest decision per creative. The log itself is append-only."""
    log = run / "decisions.jsonl"
    rows = [Decision.model_validate_json(x) for x in log.read_text().splitlines()] if log.exists() else []
    return {d.creative: d for d in rows}


def status(run: Path, folder: Path) -> str:
    d = decisions(run).get(folder.name)
    if not d:
        return "waiting"
    if d.build_sha256 != fingerprint(pipeline.load(folder), folder):
        return "changed since review"
    return {"approve": "approved", "reject": "rejected", "changes": "changes requested"}[d.verdict]


def passed(folder: Path) -> bool:
    report = folder / "qa.json"
    return report.exists() and json.loads(report.read_text())["passed"]


def decide(run: Path, folder: Path, verdict: str, reviewer: str, tags: list[str], note: str, seen: str) -> Decision:
    current = fingerprint(pipeline.load(folder), folder)
    if seen != current:
        raise ValueError("this creative changed while you were looking at it; reload and review it again")
    if verdict == "approve" and not passed(folder):
        raise ValueError("it has not passed QA, so it cannot be approved")
    d = Decision(
        creative=folder.name,
        build_sha256=current,
        verdict=verdict,
        tags=tags,
        note=note,
        reviewer=reviewer,
        at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    with (run / "decisions.jsonl").open("a") as f:
        f.write(d.model_dump_json() + "\n")
    return d


def export(run: Path, out: Path) -> list[Path]:
    written = []
    for folder in pipeline.folders(run):
        if status(run, folder) != "approved" or not passed(folder):
            continue
        creative = pipeline.load(folder)
        for network in [n for n in NETWORKS if n != "web"]:
            name, data = package(creative, folder, network)
            path = out / network / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            written.append(path)
    return written


class Verdict(BaseModel):
    verdict: str
    reviewer: str
    tags: list[str] = []
    note: str = ""
    lesson: bool = False
    seen: str


def app(run: Path, playbook: Path) -> FastAPI:
    api = FastAPI(title="PlayLoop review")

    def find(id: str) -> Path:
        folder = next((f for f in pipeline.folders(run) if f.name == id), None)
        if not folder:
            raise HTTPException(404)
        return folder

    @api.get("/", response_class=HTMLResponse)
    def home():
        return (Path(__file__).parent / "review.html").read_text()

    @api.get("/api/creatives")
    def listing():
        rows = []
        for f in pipeline.folders(run):
            c = pipeline.load(f)
            rows.append(
                {
                    "id": f.name,
                    "concept": c.concept.model_dump(),
                    "provenance": c.provenance,
                    "qa": json.loads((f / "qa.json").read_text()) if (f / "qa.json").exists() else None,
                    "status": status(run, f),
                    "seen": fingerprint(c, f),
                }
            )
        return {"tags": TAGS, "creatives": rows}

    @api.get("/play/{id}")
    def play(id: str):
        return FileResponse(find(id) / "preview.html")

    @api.post("/api/creatives/{id}")
    def submit(id: str, v: Verdict):
        if v.verdict not in ("approve", "reject", "changes") or not v.reviewer.strip():
            raise HTTPException(422, "a verdict and your name are required")
        try:
            d = decide(run, find(id), v.verdict, v.reviewer.strip(), v.tags, v.note.strip(), v.seen)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        learned = bool(v.lesson and v.note.strip()) and add_lesson(playbook, v.note)
        return {"status": status(run, find(id)), "decision": d, "learned": learned}

    return api
