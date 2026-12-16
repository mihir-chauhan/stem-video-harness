"""Canvas, palette and fonts. Everything is drawn on a fixed 1600x900 canvas so lesson coordinates are portable."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import ImageDraw, ImageFont

W, H = 1600, 900
FONT_DIR = Path(__file__).resolve().parent / "fonts"
MIN_FONT = 22  # smallest text that stays readable on a phone held sideways

# Body area: below the header rule, above the term bar (when one is shown).
BODY_TOP, BODY_BOTTOM, BODY_BOTTOM_TERM = 128, 880, 768

# name -> (fill, border, text)
DEFAULT_PALETTE = {
    "blue": ("#dbeafe", "#3b82f6", "#1e3a8a"),
    "purple": ("#ede9fe", "#8b5cf6", "#4c1d95"),
    "green": ("#dcfce7", "#22c55e", "#14532d"),
    "orange": ("#ffedd5", "#f97316", "#7c2d12"),
    "yellow": ("#fef9c3", "#eab308", "#713f12"),
    "red": ("#fee2e2", "#ef4444", "#7f1d1d"),
    "gray": ("#f3f4f6", "#9ca3af", "#1f2937"),
    "white": ("#ffffff", "#9ca3af", "#1f2937"),
    "teal": ("#ccfbf1", "#14b8a6", "#134e4a"),
    "dark": ("#9ca3af", "#4b5563", "#111827"),
    "pink": ("#fce7f3", "#ec4899", "#831843"),
}


@dataclass
class Theme:
    bg: str = "#f8f8f6"
    ink: str = "#1f2937"
    muted: str = "#6b7280"
    rule: str = "#d1d5db"
    highlight: str = "#d97706"  # outline of the thing being talked about
    highlight_fill: str = "#fde68a"
    accent: str = "#3b82f6"  # progress bar
    term_border: str = "#8b5cf6"
    term_name: str = "#6d28d9"
    palette: dict = field(default_factory=lambda: dict(DEFAULT_PALETTE))

    @classmethod
    def from_config(cls, cfg: dict | None) -> Theme:
        t = cls()
        for k, v in (cfg or {}).items():
            if k == "palette":
                t.palette.update({name: tuple(c) for name, c in v.items()})
            elif hasattr(t, k):
                setattr(t, k, v)
            else:
                raise ValueError(f"unknown theme key: {k}")
        return t

    def col(self, c: str):
        return self.palette.get(c, self.palette["blue"])


THEME = Theme()  # the active theme; render.use_theme() swaps it


def use_theme(t: Theme) -> None:
    global THEME
    THEME = t  # elements read theme.THEME at draw time


_FONTS: dict = {}


def font(n, bold=False, mono=False):
    key = (int(n), bold, mono)
    if key not in _FONTS:
        name = ("DejaVuSansMono" if mono else "DejaVuSans") + ("-Bold" if bold else "")
        _FONTS[key] = ImageFont.truetype(str(FONT_DIR / f"{name}.ttf"), int(n))
    return _FONTS[key]


def text_width(d: ImageDraw.ImageDraw, s: str, f) -> float:
    return d.textbbox((0, 0), s, font=f)[2] if s else 0


def wrap(d, s, f, width):
    out = []
    for para in str(s).split("\n"):
        line = ""
        for word in para.split(" "):
            new = (line + " " + word) if line else word
            if text_width(d, new, f) > width and line:
                out.append(line)
                line = word
            else:
                line = new
        out.append(line)
    return out


def fit(d, s, width, height, size, bold=False, mono=False, lh=1.25, minsize=MIN_FONT, warn=None, who=""):
    """Largest font <= size whose wrapped text fits (width, height). Returns (font, lines, line_height)."""
    n = size
    while True:
        f = font(n, bold, mono)
        lines = wrap(d, s, f, width)
        fits = len(lines) * n * lh <= height + 1 and all(text_width(d, ln, f) <= width + 1 for ln in lines)
        if fits or n <= minsize:
            if not fits and warn is not None:
                warn(f"text does not fit even at {n}px: {who} {str(s)[:60]!r}")
            return f, lines, n * lh
        n -= 1
