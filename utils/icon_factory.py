"""
Icon Factory for Drankense (image-based)
- Generates simple, clean PNG icons at runtime using Pillow
- Stores them under assets/icons/png
- Returns filesystem paths so you can attach them in Discord embeds

Usage in a command/handler (example):

    from utils.icon_factory import ensure_icon, embed_icon
    
    # get a path (auto-generates if missing)
    path = ensure_icon("shield", color="#8B0000")
    
    # to use in an embed with attachment
    import discord
    file, url = embed_icon("shield")
    embed = discord.Embed(title="Protección activada")
    embed.set_thumbnail(url=url)
    await ctx.send(embed=embed, file=file)

Notes:
- Icons are generated only once and cached on disk.
- You can replace generated PNGs with your own images (same filename) anytime.
"""
from __future__ import annotations

from pathlib import Path
from typing import Tuple

# Lazy import Pillow to avoid import cost if unused
try:
    from PIL import Image, ImageDraw
except Exception:  # Pillow may not be installed yet, caller can still import paths
    Image = None  # type: ignore
    ImageDraw = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
ICON_DIR = ROOT / "assets" / "icons" / "png"
ICON_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 256  # icon size (square)
BG = (0, 0, 0, 0)  # transparent background
DEFAULT_COLOR = "#8B0000"  # Drankense dark red
ACCENT = "#FFD700"  # gold accent

# ----------------------------
# Low-level drawing primitives
# ----------------------------

def _new_canvas(size: int = SIZE):
    if Image is None:
        raise RuntimeError("Pillow not available. Install with: pip install Pillow")
    return Image.new("RGBA", (size, size), BG)


def _draw_sword(d: "ImageDraw.ImageDraw", size: int, color: str):
    cx, cy = size // 2, size // 2
    blade_w = size * 0.10
    d.polygon([
        (cx - blade_w, cy - size * 0.35),
        (cx + blade_w, cy - size * 0.35),
        (cx + blade_w * 0.6, cy + size * 0.15),
        (cx - blade_w * 0.6, cy + size * 0.15),
    ], fill=color)
    # guard
    d.rectangle([(cx - size * 0.25, cy + size * 0.12), (cx + size * 0.25, cy + size * 0.18)], fill=ACCENT)
    # handle
    d.rectangle([(cx - blade_w * 0.5, cy + size * 0.18), (cx + blade_w * 0.5, cy + size * 0.35)], fill=color)


def _draw_shield(d: "ImageDraw.ImageDraw", size: int, color: str):
    pad = size * 0.15
    d.rounded_rectangle([(pad, pad), (size - pad, size - pad * 0.6)], radius=size * 0.12, fill=color)
    d.rounded_rectangle([(pad * 1.5, pad * 1.5), (size - pad * 1.5, size - pad)], radius=size * 0.08, outline=ACCENT, width=int(size * 0.03))


def _draw_hammer(d: "ImageDraw.ImageDraw", size: int, color: str):
    # head
    d.rectangle([(size * 0.25, size * 0.25), (size * 0.75, size * 0.45)], fill=color)
    # handle
    d.rectangle([(size * 0.47, size * 0.45), (size * 0.53, size * 0.85)], fill=ACCENT)


def _draw_target(d: "ImageDraw.ImageDraw", size: int, color: str):
    cx, cy = size // 2, size // 2
    for r, col in [(0.42, color), (0.30, ACCENT), (0.18, color), (0.06, ACCENT)]:
        rpx = int(size * r)
        d.ellipse([(cx - rpx, cy - rpx), (cx + rpx, cy + rpx)], outline=col, width=int(size * 0.04))


def _draw_gamepad(d: "ImageDraw.ImageDraw", size: int, color: str):
    d.rounded_rectangle([(size * 0.18, size * 0.40), (size * 0.82, size * 0.70)], radius=int(size * 0.15), fill=color)
    # buttons
    d.ellipse([(size * 0.65, size * 0.48), (size * 0.69, size * 0.52)], fill=ACCENT)
    d.ellipse([(size * 0.72, size * 0.48), (size * 0.76, size * 0.52)], fill=ACCENT)
    d.ellipse([(size * 0.695, size * 0.55), (size * 0.735, size * 0.59)], fill=ACCENT)
    # d-pad
    d.rectangle([(size * 0.30, size * 0.50), (size * 0.38, size * 0.52)], fill=ACCENT)
    d.rectangle([(size * 0.34, size * 0.46), (size * 0.36, size * 0.56)], fill=ACCENT)


def _draw_check(d: "ImageDraw.ImageDraw", size: int, color: str):
    d.line([(size * 0.25, size * 0.55), (size * 0.42, size * 0.72), (size * 0.78, size * 0.30)], fill=color, width=int(size * 0.07), joint="curve")


def _draw_cross(d: "ImageDraw.ImageDraw", size: int, color: str):
    d.line([(size * 0.28, size * 0.28), (size * 0.72, size * 0.72)], fill=color, width=int(size * 0.08))
    d.line([(size * 0.72, size * 0.28), (size * 0.28, size * 0.72)], fill=color, width=int(size * 0.08))


def _draw_exclamation(d: "ImageDraw.ImageDraw", size: int, color: str):
    d.rectangle([(size * 0.48, size * 0.25), (size * 0.52, size * 0.65)], fill=color)
    d.rectangle([(size * 0.48, size * 0.72), (size * 0.52, size * 0.78)], fill=color)


# Map icon names to drawing functions
PALETTE = {
    "bot": _draw_gamepad,
    "shield": _draw_shield,
    "sword": _draw_sword,
    "hammer": _draw_hammer,
    "target": _draw_target,
    "game": _draw_gamepad,
    "success": _draw_check,
    "error": _draw_cross,
    "warning": _draw_exclamation,
}

DEFAULTS = {
    "bot": DEFAULT_COLOR,
    "shield": DEFAULT_COLOR,
    "sword": DEFAULT_COLOR,
    "hammer": DEFAULT_COLOR,
    "target": DEFAULT_COLOR,
    "game": DEFAULT_COLOR,
    "success": "#00B894",
    "error": "#D63031",
    "warning": "#E1B12C",
}


def icon_path(name: str) -> Path:
    """Return the path where the PNG for `name` should live."""
    return ICON_DIR / f"{name}.png"


def ensure_icon(name: str, *, color: str | None = None, size: int = SIZE) -> Path:
    """Ensure a PNG icon exists on disk; generate if missing.
    Returns the path to the PNG.
    """
    path = icon_path(name)
    if path.exists():
        return path

    if Image is None or ImageDraw is None:
        raise RuntimeError("Pillow is required to generate icons. Install with: pip install Pillow")

    func = PALETTE.get(name)
    if not func:
        raise KeyError(f"Unknown icon name: {name}. Available: {sorted(PALETTE.keys())}")

    img = _new_canvas(size)
    d = ImageDraw.Draw(img)
    func(d, size, (color or DEFAULTS.get(name, DEFAULT_COLOR)))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")
    return path


def embed_icon(name: str, *, color: str | None = None) -> Tuple["object", str]:
    """Utility to prepare a Discord attachment for embed thumbnails.
    Returns (discord.File, url_string). Import discord lazily.
    """
    path = ensure_icon(name, color=color)
    import discord  # lazy import
    file = discord.File(str(path), filename=path.name)
    return file, f"attachment://{path.name}"
