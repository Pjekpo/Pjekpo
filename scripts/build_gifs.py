#!/usr/bin/env python3
# Builds the dithered GIFs: the banner (two hands reach, touch and turn into the logo) and the grainy portrait.
# Run from the repo root:  python3 scripts/build_gifs.py        (needs: pip install numpy pillow)
# Sources live in scripts/source/ (hands.png, logo.png, portrait.png). Swap a file and re-run to change the art.
# hands.png is cut from Michelangelo's Creation of Adam (public domain, via Wikimedia Commons).
# Each GIF is written twice: *-dark.gif (white ink, for dark mode) and *-light.gif (black ink, for light mode).
import os

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "source")
OUT = os.path.join(ROOT, "assets")

# ============================== CONFIG ==============================
W, H = 840, 300          # banner size on the page (px)
PIXEL = 2                # file pixels per page pixel (2 = sharp on retina screens)
FPS = 20
HAND_SCALE = 0.60        # fresco crop -> banner scale
LOGO_SIZE = 256          # logo diameter on the page (px)
APPROACH = 3.6           # seconds the hands take to meet
START_GAP = 150          # how far out (px) each hand starts
TOUCH_HOLD = 0.4         # beat between the touch and the hands coming apart
WAVE_SPEED = 360.0       # px/s the dissolve travels up the arms
HOLD = 3.6               # seconds the finished logo stays up

PORTRAIT_CROP = (60, 0, 400, 410)   # box cut from scripts/source/portrait.png
PORTRAIT_W = 130         # portrait width in cells (each cell shows as 2 px -> 260 px on the page)
PORTRAIT_FRAMES = 24
PORTRAIT_MS = 110
# ====================================================================

INK = {"dark": (255, 255, 255), "light": (0, 0, 0)}


# ----------------------------------------------------------------- dithering
def atkinson(img):
    """1-bit Atkinson dither of a float image in 0..1. Returns a bool array (True = ink)."""
    h, w = img.shape
    pad = np.zeros((h + 2, w + 3), np.float32)
    pad[:h, 1:w + 1] = img
    out = np.zeros((h, w), bool)
    for y in range(h):
        row, r1, r2 = pad[y], pad[y + 1], pad[y + 2]
        for x in range(1, w + 1):
            old = row[x]
            if old >= 0.5:
                out[y, x - 1] = True
                err = (old - 1.0) / 8.0
            else:
                err = old / 8.0
            if err:
                row[x + 1] += err
                row[x + 2] += err
                r1[x - 1] += err
                r1[x] += err
                r1[x + 1] += err
                r2[x] += err
    return out


def blur(a, r):
    return np.asarray(Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def tone(gray, mask, lo_p, hi_p, gamma, sharpen):
    """Stretch contrast inside the mask and add local contrast, so the form survives going 1-bit."""
    inside = mask > 0.5
    g = np.where(inside, gray, np.median(gray[inside]))          # no halo from the backdrop
    im = Image.fromarray(np.clip(g * 255, 0, 255).astype(np.uint8))
    g = np.asarray(im.filter(ImageFilter.UnsharpMask(radius=6, percent=sharpen, threshold=0)), np.float32) / 255
    lo, hi = np.percentile(g[inside], [lo_p, hi_p])
    return np.clip((g - lo) / (hi - lo), 0, 1) ** gamma


def ink_values(lum, mask, light, rim=0.0):
    """How much ink each pixel wants. Dark mode inks the highlights; light mode inks the shadows plus a contour."""
    edge = np.clip((1 - blur(mask, 2.0)) * 2.4, 0, 1) * (mask > 0.5)
    if not light:
        return np.maximum(lum * blur(mask, 0.8), edge * rim)
    return np.maximum((1 - lum) * 0.92, edge) * (mask > 0.5)


# ----------------------------------------------------------------- gif writer
def _lzw(data):
    """GIF LZW for 1-bit pixels (bytes of 0/1), minimum code size 2."""
    out = bytearray()
    table = {}
    get = table.get
    size, nxt = 3, 6
    buf, nbits = 4, 3                      # starts with a clear code
    code = data[0]
    for px in data[1:]:
        key = (code << 1) | px
        c = get(key)
        if c is not None:
            code = c
            continue
        buf |= code << nbits
        nbits += size
        if nbits >= 64:
            out += (buf & 0xFFFFFFFFFFFFFFFF).to_bytes(8, "little")
            buf >>= 64
            nbits -= 64
        if nxt < 4096:
            table[key] = nxt
            if nxt == (1 << size) and size < 12:
                size += 1
            nxt += 1
        else:
            buf |= 4 << nbits
            nbits += size
            table.clear()
            size, nxt = 3, 6
        code = px
    buf |= code << nbits
    nbits += size
    buf |= 5 << nbits
    nbits += size
    out += buf.to_bytes((nbits + 7) // 8, "little")
    blocks = bytearray([2])
    for i in range(0, len(out), 255):
        chunk = out[i:i + 255]
        blocks.append(len(chunk))
        blocks += chunk
    blocks.append(0)
    return bytes(blocks)


def save_gif(path, frames, ink, scale=1):
    """frames: [(bool array, ms)], True = ink. The background is transparent, so the GIF sits on any page colour.
    Each frame stores only the box that holds ink, which keeps the file small."""
    merged = []
    for arr, ms in frames:
        if merged and np.array_equal(arr, merged[-1][0]):
            merged[-1][1] += ms
        else:
            merged.append([arr, ms])
    h, w = merged[0][0].shape
    le = lambda v: int(v).to_bytes(2, "little")  # noqa: E731
    out = bytearray(b"GIF89a" + le(w * scale) + le(h * scale) + bytes([0x80, 0, 0]) + bytes([0, 0, 0, *ink]))
    out += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00"
    for arr, ms in merged:
        ys, xs = np.nonzero(arr.any(1))[0], np.nonzero(arr.any(0))[0]
        y0, y1, x0, x1 = (ys[0], ys[-1] + 1, xs[0], xs[-1] + 1) if len(ys) else (0, 1, 0, 1)
        tile = arr[y0:y1, x0:x1].astype(np.uint8)
        if scale > 1:
            tile = tile.repeat(scale, 0).repeat(scale, 1)
        out += b"\x21\xF9\x04" + bytes([(2 << 2) | 1]) + le(round(ms / 10)) + b"\x00\x00"   # clear after frame, index 0 see-through
        out += b"\x2C" + le(x0 * scale) + le(y0 * scale) + le(tile.shape[1]) + le(tile.shape[0]) + b"\x00"
        out += _lzw(tile.tobytes())
    out += b"\x3B"
    with open(path, "wb") as fh:
        fh.write(out)
    return len(merged), sum(ms for _, ms in merged)


# ----------------------------------------------------------------- banner
def ease_out(u):
    return 1 - (1 - u) ** 3


def ease_io(u):
    return np.where(u < 0.5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2)


def strip_order(pts, strips=64):
    """Order points by x-strip, then by y inside each strip, so two clouds can be paired coherently."""
    ox = np.argsort(pts[:, 0], kind="stable")
    return np.concatenate([s[np.argsort(pts[s, 1], kind="stable")] for s in np.array_split(ox, strips)])


def load_hands(light):
    la = Image.open(os.path.join(SRC, "hands.png")).convert("LA")
    w, h = int(la.width * HAND_SCALE), int(la.height * HAND_SCALE)
    la = la.resize((w, h), Image.LANCZOS)
    gray = np.asarray(la.getchannel("L"), np.float32) / 255
    mask = np.asarray(la.getchannel("A"), np.float32) / 255
    cols = np.nonzero((mask > 0.5).any(0))[0]
    gaps = np.nonzero(np.diff(cols) > 1)[0]
    split = (cols[gaps[0]] + cols[gaps[0] + 1]) // 2 if len(gaps) else w // 2
    lum = tone(gray, mask, 3, 98, 0.9, 120)
    # the arms dissolve into scattered dots toward the outer edges
    x = np.arange(w, dtype=np.float32)
    fade = np.clip(np.minimum(x, w - 1 - x) / 110.0, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    on = atkinson(ink_values(lum, mask, light) * fade[None, :] * 0.97) & (mask > 0.35)
    ys, xs = np.nonzero(on)
    left = xs < split
    lcols = cols[cols < split]
    rcols = cols[cols >= split]
    ltx, rtx = lcols.max(), rcols.min()                    # the two fingertips that face each other
    lty = np.nonzero(mask[:, ltx - 2] > 0.5)[0].mean()
    rty = np.nonzero(mask[:, rtx + 2] > 0.5)[0].mean()
    return (xs[left], ys[left], ltx, lty), (xs[~left], ys[~left], rtx, rty)


def load_logo():
    a = Image.open(os.path.join(SRC, "logo.png")).convert("L")
    a = a.crop(a.point(lambda v: 255 if v > 127 else 0).getbbox()).resize((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)
    return np.asarray(a) > 127


def banner_frames(light=False):
    rng = np.random.default_rng(7)
    (lx, ly, ltx, lty), (rx, ry, rtx, rty) = load_hands(light)
    cx, cy = W // 2, H // 2
    # touch pose: both fingertips land on the centre point
    P = np.concatenate([np.stack([lx + (cx - ltx), ly + int(round(cy - lty))], 1),
                        np.stack([rx + (cx - rtx) + 1, ry + int(round(cy - rty))], 1)]).astype(np.float32)
    side = np.concatenate([-np.ones(len(lx)), np.ones(len(rx))]).astype(np.float32)
    n = len(P)

    logo = load_logo()
    oy, ox = (H - LOGO_SIZE) // 2, (W - LOGO_SIZE) // 2
    qy, qx = np.nonzero(logo)
    Q_all = np.stack([qx + ox, qy + oy], 1).astype(np.float32)
    if n >= len(Q_all):
        T = np.concatenate([Q_all, Q_all[rng.integers(0, len(Q_all), n - len(Q_all))]])
    else:
        T = Q_all[rng.permutation(len(Q_all))[:n]]
    Q = np.empty_like(P)
    Q[strip_order(P)] = T[strip_order(T)]
    logo_full = np.zeros((H, W), bool)
    logo_full[oy:oy + LOGO_SIZE, ox:ox + LOGO_SIZE] = logo

    C = np.array([cx, cy], np.float32)
    delay = TOUCH_HOLD + np.linalg.norm(P - C, axis=1) / WAVE_SPEED + rng.random(n) * 0.22
    dur = 1.0 + rng.random(n) * 0.5
    d = Q - P                                     # curved flight: the dust swirls round the centre
    perp = np.stack([-d[:, 1], d[:, 0]], 1)
    ctrl = (P + Q) / 2 + perp * (0.32 + 0.25 * rng.random(n))[:, None] + (C - (P + Q) / 2) * 0.15
    reveal = rng.random(n)                        # order in which dots appear at the start
    morph_len = float((delay + dur).max()) + 0.05

    # the banner's left and right edges are a soft screen of dots, so the arms never end in a hard cut
    ramp = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / 70.0, 0, 1)
    edge = rng.random((H, W)) < (ramp * ramp * (3 - 2 * ramp))[None, :]

    def plot(canvas, pts, keep=None):
        x = np.rint(pts[:, 0]).astype(np.int32)
        y = np.rint(pts[:, 1]).astype(np.int32)
        ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        if keep is not None:
            ok &= keep
        x, y = x[ok], y[ok]
        on = edge[y, x]
        canvas[y[on], x[on]] = True

    sp_ang = rng.random(180) * np.pi * 2
    sp_spd = 0.45 + rng.random(180) * 0.7
    sp_life = rng.random(180)

    def spark(canvas, u):
        """Dust thrown out from the touch point, plus a four-point flare that shrinks back into it."""
        r = 6 + 170 * ease_out(u) * sp_spd
        pts = np.stack([cx + np.cos(sp_ang) * r, cy + np.sin(sp_ang) * r], 1)
        keep = sp_life > u ** 0.8
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            plot(canvas, pts + (dx, dy), keep)
        if u < 0.6:
            k = (1 - u / 0.6) ** 1.5
            for length, (ax, ay) in ((int(120 * k), (1, 0)), (int(58 * k), (0, 1))):
                for s in range(-length, length + 1):
                    thick = 2 if abs(s) < length * 0.35 else (1 if abs(s) < length * 0.7 else 0)
                    if thick == 0 and s % 2:
                        continue
                    for t in range(-thick, thick + 1):
                        px, py = cx + s * ax + t * ay, cy + s * ay + t * ax
                        if 0 <= px < W and 0 <= py < H:
                            canvas[py, px] = True

    frames = []
    dt = 1.0 / FPS
    ms = int(round(1000 * dt))
    apart = np.stack([side * START_GAP, np.zeros(n)], 1)

    # 1. the approach: the loop opens on both hands in view (so a paused GIF still shows them), then they drift together
    for i in range(int(APPROACH * FPS)):
        u = (i * dt / APPROACH) ** 1.35                      # eases off the mark, then slows right down before the touch
        off = int(round(START_GAP * (1 - ease_out(u))))
        c = np.zeros((H, W), bool)
        plot(c, P + np.stack([side * off, np.zeros(n)], 1))
        frames.append((c, ms))

    # 2. touch: a spark, then the hands come apart from the fingertips back and pour into the logo
    for i in range(int(morph_len * FPS) + 1):
        t = i * dt
        e = ease_io(np.clip((t - delay) / dur, 0, 1))[:, None]
        c = np.zeros((H, W), bool)
        plot(c, (1 - e) ** 2 * P + 2 * (1 - e) * e * ctrl + e ** 2 * Q)
        if t < 0.9:
            spark(c, t / 0.9)
        frames.append((c, ms))

    # 3. the logo locks in solid (a ring of dust kicks out), holds, and a grain sweep passes over it
    yy, xx = np.mgrid[0:H, 0:W]
    noise = rng.random((H, W))
    rr = np.hypot(xx - cx, yy - cy)
    for i in range(12):
        u = i / 11
        r0 = LOGO_SIZE / 2 + 4 + 150 * ease_out(u)
        ring = (np.abs(rr - r0) < 5 * (1 - u) + 1.5) & (noise < 0.55 * (1 - u) ** 1.3)
        frames.append((logo_full | ring, ms))
    frames.append((logo_full.copy(), int(HOLD * 0.42 * 1000)))
    for i in range(16):
        pos = ox - 60 + (LOGO_SIZE + 120) * (i / 15)
        band = np.abs((xx - (yy - cy) * 0.5) - pos) / 34.0
        frames.append((logo_full & ~((band < 1) & (noise < (1 - band) * 0.9)), ms))
    frames.append((logo_full.copy(), int(HOLD * 0.42 * 1000)))

    # 4. the logo crumbles from the rim inwards while the hands fade back in, ready for the loop to restart
    order = (1 - np.clip(rr / (LOGO_SIZE / 2), 0, 1)) * 0.6 + noise * 0.4
    fade_n = 14
    for i in range(1, fade_n + 1):
        c = logo_full & (order > i / 8 * 1.02)
        plot(c, P + apart, reveal < max(0.0, (i - 2) / (fade_n - 2)) ** 1.6)
        frames.append((c, 2 * ms))
    return frames


# ----------------------------------------------------------------- portrait
def portrait_frames(light=False):
    rng = np.random.default_rng(11)
    im = Image.open(os.path.join(SRC, "portrait.png")).convert("RGBA").crop(PORTRAIT_CROP)
    w = PORTRAIT_W
    h = int(round(w * im.height / im.width))
    im = im.resize((w, h), Image.LANCZOS)
    rgb = np.asarray(im.convert("RGB"), np.float32) / 255
    mask = np.asarray(im.getchannel("A"), np.float32) / 255
    lum = tone(rgb @ np.array([0.299, 0.587, 0.114], np.float32), mask, 1, 99.7, 1.5, 160)
    lum = 0.05 + 0.95 * lum
    mask = mask * np.clip((h - 1 - np.arange(h, dtype=np.float32)) / 10.0, 0, 1)[:, None]   # the chin fades out instead of a hard cut
    v = ink_values(lum, (mask > 0.5).astype(np.float32), light, rim=0.42)                   # faint contour so dark hair still reads
    base = atkinson(v * np.clip(mask * 2, 0, 1)) & (mask > 0.15)

    # living grain: neighbouring on/off cells trade places a little on every frame
    ys, xs = np.nonzero(base[:, :-1] != base[:, 1:])
    frames = []
    for i in range(PORTRAIT_FRAMES):
        f = base.copy()
        pick = rng.random(len(ys)) < 0.10
        y, x = ys[pick], xs[pick]
        f[y, x], f[y, x + 1] = base[y, x + 1], base[y, x]
        if i in (PORTRAIT_FRAMES - 7, PORTRAIT_FRAMES - 6):       # one short signal glitch per loop
            for _ in range(2):
                y0 = int(rng.integers(8, h - 20))
                y1 = y0 + int(rng.integers(2, 7))
                f[y0:y1] = np.roll(f[y0:y1], int(rng.choice([-4, -3, 3, 4])), axis=1)
        frames.append((f, PORTRAIT_MS))
    return frames


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for theme in ("dark", "light"):
        light = theme == "light"
        for name, frames, scale in ((f"banner-{theme}.gif", banner_frames(light), PIXEL),
                                    (f"portrait-{theme}.gif", portrait_frames(light), 2 * PIXEL)):
            path = os.path.join(OUT, name)
            n, total = save_gif(path, frames, INK[theme], scale)
            print(f"{name}: {n} frames, {total / 1000:.1f}s loop, {os.path.getsize(path) / 1e6:.2f} MB")
