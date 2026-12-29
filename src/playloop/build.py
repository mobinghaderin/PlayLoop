"""Compile a creative into one self-contained HTML file per ad network."""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .models import Creative, Network

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "engine"
STORE_URL = "https://play.google.com/store/apps/details?id=com.example.lanterncove"
MB = 1024 * 1024
EXIT_API = "https://tpc.googlesyndication.com/pagead/gadgets/html5/api/exitapi.js"


@dataclass(frozen=True)
class NetworkSpec:
    cap: int
    zipped: bool
    call: str  # the only click-out the network accepts
    head: str = ""
    allowed_urls: tuple[str, ...] = ()


# Limits as published by each network, checked December 2026. Sources are in docs/networks.md.
NETWORKS: dict[Network, NetworkSpec] = {
    "web": NetworkSpec(5 * MB, False, "pl-store"),
    "applovin": NetworkSpec(5 * MB, False, "mraid.open"),
    "unity": NetworkSpec(5 * MB, False, "mraid.open"),
    "meta": NetworkSpec(2 * MB, False, "FbPlayableAd.onCTAClick"),
    "google": NetworkSpec(
        5 * MB,
        True,
        "ExitApi.exit",
        head=f'<meta name="ad.orientation" content="portrait,landscape">\n<script src="{EXIT_API}"></script>\n',
        allowed_urls=(EXIT_API,),
    ),
}


def data_uri(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def js(value: object) -> str:
    """JSON that is safe inside a <script> element, whatever text a model produced."""
    return json.dumps(value).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def compile_html(creative: Creative, folder: Path, network: Network = "web") -> str:
    spec = NETWORKS[network]
    assets = {}
    if creative.background:
        raw = (folder / creative.background).read_bytes()
        assets["background"] = data_uri(raw, "image/webp")
    data = ";".join(
        f"window.{k}={js(v)}"
        for k, v in {
            "PL_NETWORK": network,
            "PL_STORE_URL": STORE_URL,
            "PL_SPEC": creative.engine_spec(),
            "PL_ASSETS": assets,
        }.items()
    )
    hazard = creative.hazard_source.replace("</", "<\\/")
    engine = "\n".join((ENGINE / f).read_text() for f in ("core.js", "art.js", "net.js", "game.js"))
    font = data_uri((ENGINE / "fonts/lilita-one-latin-400-normal.woff2").read_bytes(), "font/woff2")
    parts = {
        "TITLE": html.escape(creative.concept.headline),
        "HEAD": spec.head,
        "FONT": font,
        "BG": creative.palette.panel,
        "DATA": data,
        "HAZARD": f"window.PL_HAZARD=(function(){{{hazard}\nreturn drawHazard}})();",
        "ENGINE": engine,
    }
    # Split the template instead of chaining replace(), so "{{...}}" inside generated text stays text.
    out = []
    for i, piece in enumerate((ENGINE / "index.html").read_text().split("{{")):
        if i:
            key, _, rest = piece.partition("}}")
            out.append(parts[key])
            piece = rest
        out.append(piece)
    return "".join(out)


def package(creative: Creative, folder: Path, network: Network) -> tuple[str, bytes]:
    """Return (file name, bytes) exactly as it would be uploaded."""
    page = compile_html(creative, folder, network).encode()
    if not NETWORKS[network].zipped:
        return f"{creative.id}-{network}.html", page
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        # A fixed timestamp keeps the archive reproducible, so its hash can be approved.
        z.writestr(zipfile.ZipInfo("index.html", (2026, 1, 1, 0, 0, 0)), page, zipfile.ZIP_DEFLATED)
    return f"{creative.id}-{network}.zip", buf.getvalue()


def fingerprint(creative: Creative, folder: Path) -> str:
    """One hash over every network's package. An approval is valid for this hash and nothing else."""
    h = hashlib.sha256()
    for network in NETWORKS:
        name, data = package(creative, folder, network)
        h.update(name.encode() + hashlib.sha256(data).digest())
    return h.hexdigest()
