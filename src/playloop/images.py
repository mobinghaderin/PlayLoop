"""Backdrops from a diffusion model. The character and tiles are never generated: they stay on-model."""

from __future__ import annotations

import io
from pathlib import Path

STYLE = (
    ", empty scene, no characters, stylized 3d cartoon mobile game background art, soft rounded shapes, "
    "warm rim light, vibrant colors, clean composition, open space in the center, highly detailed"
)
MODEL = "SimianLuo/LCM_Dreamshaper_v7"  # MIT licence, 4 steps, usable on a CPU


class Painter:
    def __init__(self, model: str = MODEL):
        import torch
        from diffusers import DiffusionPipeline

        self.name = model
        self._torch = torch
        self._pipe = DiffusionPipeline.from_pretrained(model, torch_dtype=torch.float32, safety_checker=None)
        self._pipe.set_progress_bar_config(disable=True)

    def paint(self, prompt: str, seed: int, steps: int = 5):
        g = self._torch.Generator().manual_seed(seed)
        return self._pipe(
            prompt=prompt + STYLE,
            num_inference_steps=steps,
            guidance_scale=8.0,
            width=640,
            height=640,
            generator=g,
        ).images[0]


def save(image, path: Path, limit: int = 160_000) -> int:
    """WebP at the best quality that fits the budget (Meta allows 2 MB for the whole ad)."""
    for quality in (88, 80, 70, 60, 45):
        buf = io.BytesIO()
        image.convert("RGB").save(buf, "WEBP", quality=quality, method=6)
        if buf.tell() <= limit:
            break
    path.write_bytes(buf.getvalue())
    return buf.tell()


def usable(image) -> bool:
    """Rejects the blank or near-black frames diffusion models sometimes return."""
    grey = image.convert("L").resize((64, 64))
    px = list(grey.getdata())
    mean = sum(px) / len(px)
    return 25 < mean < 235 and (sum((p - mean) ** 2 for p in px) / len(px)) ** 0.5 > 12
