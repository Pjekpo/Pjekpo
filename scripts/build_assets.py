#!/usr/bin/env python3
# Builds the one-ink SVGs: the typing line, the connect tiles and the tech stack grid (dark + light versions of each).
# Run from the repo root:  python3 scripts/build_assets.py      (needs: pip install fonttools, only to rebuild glyphs.json)
# Edit the CONFIG block below and re-run to change the lines, links or stack.
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")
sys.path.insert(0, HERE)

from brand import INK, THEMES, WIDTH, svg  # noqa: E402

# ============================== CONFIG ==============================
TYPING = [
    "Founder of Upward Forge",
    "I build AI agents, RAG systems and automations",
    "Python / TypeScript / C#",
    "Microsoft Certified: Azure AI Fundamentals",
]

# file name, icon   (the links themselves live in README.md)
CONNECT = [("linkedin", "mono:in"), ("email", "mail"), ("portfolio", "globe")]

# label, icon: a slug from icons.json, "mono:XX" for a lettered tile, or "spark"
STACK = [
    ("Python", "python"), ("TypeScript", "typescript"), ("JavaScript", "javascript"), ("C#", "mono:C#"),
    ("C++", "cplusplus"), ("HTML", "html5"), ("CSS", "css"), ("PostgreSQL", "postgresql"),
    ("OpenAI", "spark"), ("scikit-learn", "scikitlearn"), ("pandas", "pandas"), ("FastAPI", "fastapi"),
    ("Node.js", "nodedotjs"), ("React", "react"), ("Next.js", "nextdotjs"), (".NET", "dotnet"),
    ("Supabase", "supabase"), ("Docker", "docker"), ("AWS", "mono:AWS"), ("Azure", "mono:Az"),
    ("Actions", "githubactions"), ("Vercel", "vercel"), ("Git", "git"), ("Figma", "figma"),
]
STACK_COLS = 12
# ====================================================================

FONT_FILES = {
    "mono4": "jetbrains-mono-latin-400-normal.woff",
    "mono5": "jetbrains-mono-latin-500-normal.woff",
    "mono7": "jetbrains-mono-latin-700-normal.woff",
}


def export_glyphs():
    """Turn the font files into plain outline data (glyphs.json) so the SVGs need no font at view time."""
    from fontTools.pens.basePen import BasePen
    from fontTools.ttLib import TTFont

    class Rec(BasePen):
        def __init__(self, gs):
            super().__init__(gs)
            self.cmds = []

        def _moveTo(self, p):
            self.cmds.append(["M", [round(p[0]), round(p[1])]])

        def _lineTo(self, p):
            self.cmds.append(["L", [round(p[0]), round(p[1])]])

        def _curveToOne(self, a, b, c):
            self.cmds.append(["C", [round(v) for pt in (a, b, c) for v in pt]])

        def _qCurveToOne(self, a, b):
            self.cmds.append(["Q", [round(v) for pt in (a, b) for v in pt]])

        def _closePath(self):
            self.cmds.append(["Z", []])

        def _endPath(self):
            pass

    out = {}
    for key, fn in FONT_FILES.items():
        f = TTFont(os.path.join(HERE, "fonts", fn))
        cmap, gs = f.getBestCmap(), f.getGlyphSet()
        glyphs = {}
        for ch in [chr(c) for c in range(32, 127)] + list("·•…"):
            name = cmap.get(ord(ch))
            if name:
                pen = Rec(gs)
                gs[name].draw(pen)
                glyphs[ch] = [f["hmtx"][name][0], pen.cmds]
        out[key] = {"upm": f["head"].unitsPerEm, "glyphs": glyphs}
    with open(os.path.join(HERE, "glyphs.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"))


def save(rel, content):
    path = os.path.join(ASSETS, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


ICONS = json.load(open(os.path.join(HERE, "icons.json"), encoding="utf-8"))
SPARK = "M12 1.5C12.9 8 16 11.1 22.5 12 16 12.9 12.9 16 12 22.5 11.1 16 8 12.9 1.5 12 8 11.1 11.1 8 12 1.5Z"


def icon(kind, cx, cy, size, color):
    """An icon 'size' px across, centred on (cx, cy), in one colour."""
    import textpath as tp
    x, y, s = cx - size / 2, cy - size / 2, size / 24
    place = f'transform="translate({x:.2f},{y:.2f}) scale({s:.4f})"'
    if kind.startswith("mono:"):
        label = kind[5:]
        fs = size * (0.74 if len(label) <= 2 else 0.54)
        return tp.text(label, "mono7", fs, cx, cy + fs * 0.36, color, anchor="middle")
    if kind == "spark":
        return f'<path {place} d="{SPARK}" fill="{color}"/>'
    if kind == "mail":
        return (f'<g {place} stroke="{color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round">'
                f'<rect x="2.5" y="5" width="19" height="14" rx="2.2"/><path d="M3.2 7l8.8 6.6L20.8 7"/></g>')
    if kind == "globe":
        return (f'<g {place} stroke="{color}" stroke-width="1.8" stroke-linecap="round">'
                f'<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4.2" ry="9.5"/>'
                f'<path d="M2.5 12h19M4 7.2h16M4 16.8h16"/></g>')
    return f'<path {place} d="{ICONS[kind]["path"]}" fill="{color}"/>'


# ----------------------------------------------------------------- typing line
def build_typing(theme):
    import textpath as tp
    ink = INK[theme]
    w, h, fs, y = WIDTH, 30, 16, 21
    font = "mono5"
    adv = tp.measure("M", font, fs)
    events, t = [], 0.0                 # (time, line index, characters showing)
    for i, line in enumerate(TYPING):
        n = len(line)
        for c in range(1, n + 1):
            events.append((t, i, c))
            t += 0.06
        t += 2.0
        for c in range(n - 1, -1, -1):
            events.append((t, i, c))
            t += 0.025
        t += 0.4
    total = t
    keys = ";".join(f"{e[0] / total:.5f}" for e in events)
    starts = [w / 2 - len(line) * adv / 2 for line in TYPING]
    defs, body = [], []
    for i, line in enumerate(TYPING):
        vals = ";".join(f"{(e[2] * adv if e[1] == i else 0):.1f}" for e in events)
        init = len(line) * adv + 2 if i == 0 else 0      # first line shows in full if animation is off
        defs.append(f'<clipPath id="c{i}"><rect x="{starts[i]:.1f}" y="0" width="{init:.1f}" height="{h}">'
                    f'<animate attributeName="width" values="{vals}" keyTimes="{keys}" dur="{total:.2f}s" '
                    f'calcMode="discrete" repeatCount="indefinite"/></rect></clipPath>')
        body.append(f'<g clip-path="url(#c{i})" opacity="0.86">{tp.text(line, font, fs, starts[i], y, ink)}</g>')
    cx = ";".join(f"{starts[e[1]] + e[2] * adv + 3:.1f}" for e in events)
    body.append(f'<rect x="{starts[0] + len(TYPING[0]) * adv + 3:.1f}" y="{y - fs * 0.8:.1f}" width="{adv * 0.9:.1f}" '
                f'height="{fs * 1.02:.1f}" fill="{ink}">'
                f'<animate attributeName="x" values="{cx}" keyTimes="{keys}" dur="{total:.2f}s" calcMode="discrete" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></rect>')
    save(f"typing-{theme}.svg", svg(w, h, "".join(body), " | ".join(TYPING), "".join(defs)))


# ----------------------------------------------------------------- connect tiles
def build_connect(theme):
    ink = INK[theme]
    s = 46
    for name, kind in CONNECT:
        body = (f'<rect x="0.75" y="0.75" width="{s - 1.5}" height="{s - 1.5}" rx="11" stroke="{ink}" stroke-opacity="0.45" stroke-width="1.5"/>'
                + icon(kind, s / 2, s / 2, 24, ink))
        save(f"connect/{name}-{theme}.svg", svg(s, s, body, name))


# ----------------------------------------------------------------- tech stack
def build_stack(theme):
    import textpath as tp
    ink = INK[theme]
    tile, pitch, label_h, row_gap = 52, 68, 20, 16
    rows = [STACK[i:i + STACK_COLS] for i in range(0, len(STACK), STACK_COLS)]
    w = WIDTH
    h = len(rows) * (tile + label_h) + (len(rows) - 1) * row_gap + 4
    slot, pause = 0.26, 2.6
    total = len(STACK) * slot + pause
    defs, body, k = [], [], 0
    for r, row in enumerate(rows):
        x0 = (w - (len(row) * pitch - (pitch - tile))) / 2
        y = 2 + r * (tile + label_h + row_gap)
        for c, (label, kind) in enumerate(row):
            x = x0 + c * pitch
            cx, cy = x + tile / 2, y + tile / 2
            a, b = (0.3 + k * slot) / total, (0.3 + (k + 1) * slot) / total
            blink = (f'<animate attributeName="opacity" values="{{}}" keyTimes="0;{a:.4f};{b:.4f}" dur="{total:.2f}s" '
                     f'calcMode="discrete" repeatCount="indefinite"/>')
            box = f'x="{x + 0.75:.2f}" y="{y + 0.75:.2f}" width="{tile - 1.5}" height="{tile - 1.5}" rx="12"'
            # a cursor runs through the grid: each tile flips to solid ink with the icon cut out, one after another
            defs.append(f'<mask id="m{k}"><rect {box} fill="#fff"/>{icon(kind, cx, cy, 26, "#000")}</mask>')
            body.append(f'<rect {box} stroke="{ink}" stroke-opacity="0.32" stroke-width="1.5"/>'
                        f'<g>{icon(kind, cx, cy, 26, ink)}{blink.format("1;0;1")}</g>'
                        f'<rect {box} fill="{ink}" mask="url(#m{k})" opacity="0">{blink.format("0;1;0")}</rect>'
                        + tp.text(label, "mono4", 8.6, cx, y + tile + 13, ink, anchor="middle", extra='opacity="0.62"'))
            k += 1
    save(f"stack-{theme}.svg", svg(w, h, "".join(body), "Tech stack: " + ", ".join(n for n, _ in STACK), "".join(defs)))


if __name__ == "__main__":
    export_glyphs()
    for theme in THEMES:
        build_typing(theme)
        build_connect(theme)
        build_stack(theme)
    print("svg assets built in", ASSETS)
