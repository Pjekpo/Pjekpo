# One-ink palette and small SVG helpers shared by build_assets.py and update_stats.py.
# Everything is drawn in a single ink on a clear background: white ink for dark mode, black ink for light mode.
from xml.sax.saxutils import escape

INK = {"dark": "#FFFFFF", "light": "#000000"}
THEMES = ("dark", "light")
WIDTH = 840          # matches the banner, so every block lines up


def esc(s):
    return escape(s, {'"': "&quot;"})


def svg(w, h, body, label, defs=""):
    d = f"<defs>{defs}</defs>" if defs else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'fill="none" role="img" aria-label="{esc(label)}"><title>{esc(label)}</title>{d}{body}</svg>')


def frame(w, h, ink, r=10, op=0.28):
    return f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{r}" stroke="{ink}" stroke-opacity="{op}"/>'
