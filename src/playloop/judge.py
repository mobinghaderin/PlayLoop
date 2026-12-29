"""A blind comprehension test. A vision model sees only the opening frame, never the brief, and says what
is going on. If a stranger cannot name the danger, the hook is not working.

Advisory: the answer is shown to the reviewer and can never approve or block a creative.
"""

from __future__ import annotations

import io

from .llm import LLM, parse_json

SYSTEM = "You look at one frame of a mobile game ad you have never seen. Answer from the picture only. Reply with JSON."
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["what_happens", "danger", "looks_broken"],
    "properties": {
        "what_happens": {"type": "string", "description": "one short sentence"},
        "danger": {"type": "string", "description": "exactly one of the listed options"},
        "looks_broken": {"type": "string", "description": "'no', or what looks like a visual glitch"},
    },
}


WATER = {"water", "flood", "flooding", "tide", "tides", "wave", "waves", "leak", "leaky", "rain"}


def alike(a: str, b: str) -> bool:
    """Two options that a stranger could fairly use for the same picture."""
    plain = {"rising", "creeping", "giant", "angry", "of", "the"}
    x, y = set(a.lower().split()) - plain, set(b.lower().split()) - plain
    return bool(x & y) or bool(x & WATER and y & WATER)


def comprehension(llm: LLM, frame: bytes, threat: str, others: list[str]) -> dict:
    from PIL import Image

    im = Image.open(io.BytesIO(frame)).convert("RGB")
    im.thumbnail((512, 768))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    # one case for all, so the brief's own threats do not stand out from the decoys
    options = sorted({o.lower() for o in (threat, *(o for o in others if not alike(o, threat)), "nothing dangerous")})
    ask = "What is happening, and which of these is the danger to the character? Options: " + "; ".join(options)
    answer = parse_json(llm.ask(SYSTEM, ask, schema=SCHEMA, image=buf.getvalue()))
    got = str(answer.get("danger", "")).strip().lower()
    return {
        "judge": llm.name,
        "understood": got == threat.lower(),
        "options": options,
        "answer": got,
        "what_happens": str(answer.get("what_happens", ""))[:200],
        "looks_broken": str(answer.get("looks_broken", ""))[:200],
    }
