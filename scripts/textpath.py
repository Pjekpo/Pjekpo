# Turns text into SVG <path> outlines using glyphs.json, so the SVGs look the same on every device (no font needed).
# Used by build_assets.py and update_stats.py (standard library only).
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_FONTS = None


def fonts():
    global _FONTS
    if _FONTS is None:
        with open(os.path.join(_HERE, "glyphs.json"), encoding="utf-8") as f:
            _FONTS = json.load(f)
    return _FONTS


def _glyph(font, ch):
    g = font["glyphs"]
    return g.get(ch) or g.get("?")


def measure(text, font, size, tracking=0.0):
    f = fonts()[font]
    s = size / f["upm"]
    w = 0.0
    for i, ch in enumerate(text):
        w += _glyph(f, ch)[0] * s
        if i < len(text) - 1:
            w += tracking
    return w


def path_d(text, font, size, x, y, tracking=0.0, anchor="start"):
    """Return (d, width). y is the text baseline."""
    f = fonts()[font]
    s = size / f["upm"]
    w = measure(text, font, size, tracking)
    if anchor == "middle":
        x -= w / 2
    elif anchor == "end":
        x -= w
    out = []
    cx = x
    for ch in text:
        adv, cmds = _glyph(f, ch)
        for c, nums in cmds:
            pts = [f"{cx + nums[j] * s:.1f} {y - nums[j + 1] * s:.1f}" for j in range(0, len(nums), 2)]
            out.append(c + " ".join(pts))
        cx += adv * s + tracking
    return "".join(out), w


def text(t, font, size, x, y, fill, tracking=0.0, anchor="start", extra=""):
    d, _ = path_d(t, font, size, x, y, tracking, anchor)
    return f'<path d="{d}" fill="{fill}" {extra}/>'


def rich(segments, font, size, x, y, tracking=0.0, anchor="start", extra=""):
    """segments: [(text, fill), ...] drawn on one line."""
    full = "".join(s for s, _ in segments)
    w = measure(full, font, size, tracking)
    if anchor == "middle":
        x -= w / 2
    elif anchor == "end":
        x -= w
    parts, cx = [], x
    for t, fill in segments:
        if not t:
            continue
        d, sw = path_d(t, font, size, cx, y, tracking)
        parts.append(f'<path d="{d}" fill="{fill}" {extra}/>')
        cx += sw + tracking
    return "".join(parts), w


def wrap(t, font, size, max_w):
    words, lines, cur = t.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if measure(trial, font, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines
