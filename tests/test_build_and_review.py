import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from playloop import pipeline, review
from playloop.build import compile_html, fingerprint, package


def stage(run, creative, passed=True):
    folder = run / creative.id
    pipeline.save(creative, folder)
    (folder / "qa.json").write_text(json.dumps({"passed": passed, "checks": []}))
    (folder / "preview.html").write_text(compile_html(creative, folder))
    return folder


def test_generated_text_cannot_break_out_of_the_page(creative, tmp_path):
    evil = "</script><b>{{DATA}}"
    creative.concept.headline = evil
    html = compile_html(creative, tmp_path)
    assert "</script><b>" not in html and html.count("{{DATA}}") == 2  # title and spec, both inert


def test_packages_are_reproducible(creative, tmp_path):
    name, data = package(creative, tmp_path, "google")
    assert name.endswith(".zip") and data == package(creative, tmp_path, "google")[1]
    page = zipfile.ZipFile(io.BytesIO(data)).read("index.html").decode()
    assert "exitapi.js" in page and "exitapi.js" not in package(creative, tmp_path, "unity")[1].decode()


def test_only_approved_builds_are_exported(creative, tmp_path):
    run = tmp_path / "run"
    folder = stage(run, creative)
    out = tmp_path / "out"
    assert review.export(run, out) == []
    review.decide(run, folder, "approve", "Ada", [], "", fingerprint(creative, folder))
    assert len(review.export(run, out)) == 4
    # One changed word voids the approval.
    creative.concept.headline = "Help Otto!"
    pipeline.save(creative, folder)
    assert review.status(run, folder) == "changed since review"
    assert review.export(run, tmp_path / "again") == []


def test_failed_qa_cannot_be_approved(creative, tmp_path):
    folder = stage(tmp_path, creative, passed=False)
    with pytest.raises(ValueError, match="not passed QA"):
        review.decide(tmp_path, folder, "approve", "Ada", [], "", fingerprint(creative, folder))


def test_review_api(creative, tmp_path, tmp_book):
    run = tmp_path / "run"
    stage(run, creative)
    api = TestClient(review.app(run, tmp_book))
    row = api.get("/api/creatives").json()["creatives"][0]
    assert row["status"] == "waiting" and "<canvas" in api.get("/play/rising-water").text
    body = {
        "verdict": "changes",
        "reviewer": "Ada",
        "note": "Show the lighthouse",
        "lesson": True,
        "seen": row["seen"],
    }
    assert api.post("/api/creatives/rising-water", json=body | {"seen": "stale"}).status_code == 409
    done = api.post("/api/creatives/rising-water", json=body).json()
    assert done["status"] == "changes requested" and done["learned"]
    assert "Show the lighthouse" in tmp_book.read_text()
    assert api.get("/play/..%2Fsecret").status_code == 404
