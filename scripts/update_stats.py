#!/usr/bin/env python3
# Pulls live GitHub numbers (GraphQL) and draws the one-ink streak card and 30-day activity graph. Standard library only.
# Run daily by .github/workflows/profile.yml.  Local:  GITHUB_TOKEN=xxx python3 scripts/update_stats.py --user Pjekpo
# Flags: --demo (sample data for previews)  --placeholder (writes "syncing" cards)  --out DIR
import argparse
import datetime as dt
import json
import math
import os
import random
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textpath as tp  # noqa: E402
from brand import INK, THEMES, WIDTH, frame, svg  # noqa: E402

ACTIVITY_DAYS = 30
API = "https://api.github.com/graphql"

Q_USER = "query($login:String!){ user(login:$login){ createdAt } }"
Q_YEAR = """query($login:String!,$from:DateTime!,$to:DateTime!){ user(login:$login){
  contributionsCollection(from:$from,to:$to){ contributionCalendar{ weeks{ contributionDays{ date contributionCount } } } } } }"""


def gql(query, variables, token):
    req = urllib.request.Request(
        API, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]


def fetch(user, token):
    created = dt.datetime.fromisoformat(gql(Q_USER, {"login": user}, token)["user"]["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    days = {}
    for y in range(created.year, now.year + 1):
        frm = max(created, dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc))
        to = min(now, dt.datetime(y, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        cal = gql(Q_YEAR, {"login": user, "from": frm.isoformat(), "to": to.isoformat()}, token)
        for w in cal["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                day = dt.date.fromisoformat(d["date"])
                if day <= now.date():
                    days[day] = d["contributionCount"]
    return {"created": created.date(), "today": now.date(), "days": days}


def demo():
    rnd = random.Random(11)
    today = dt.datetime.now(dt.timezone.utc).date()
    created, days = dt.date(2022, 9, 20), {}
    d = created
    while d <= today:
        days[d] = rnd.choice([1, 2, 3, 4, 6, 9, 12]) if rnd.random() < (0.78 if (today - d).days < 120 else 0.32) else 0
        d += dt.timedelta(days=1)
    for i in range(16):
        days[today - dt.timedelta(days=i)] = max(1, days[today - dt.timedelta(days=i)])
    return {"created": created, "today": today, "days": days}


def streaks(days, today):
    cur, d = 0, today
    if days.get(d, 0) == 0:
        d -= dt.timedelta(days=1)
    end = d
    while days.get(d, 0) > 0:
        cur += 1
        d -= dt.timedelta(days=1)
    cur_rng = (d + dt.timedelta(days=1), end) if cur else None
    best, best_rng, run, start = 0, None, 0, None
    for day in sorted(days):
        if days[day] > 0:
            if run == 0:
                start = day
            run += 1
            if run > best:
                best, best_rng = run, (start, day)
        else:
            run = 0
    return cur, cur_rng, best, best_rng


# ----------------------------------------------------------------- drawing
def cap(text, x, y, ink, op=0.72, anchor="middle", size=10.5):
    return tp.text(text, "mono5", size, x, y, ink, tracking=1.7, anchor=anchor, extra=f'opacity="{op}"')


def small(text, x, y, ink, op=0.5, anchor="middle"):
    return tp.text(text, "mono4", 10.5, x, y, ink, anchor=anchor, extra=f'opacity="{op}"')


FLAME = [["....X....", "....XX...", "...XXX...", "..XXXX.X.", ".XXXXXXX.", ".XXXXXXXX", "XXXX.XXXX", "XXX...XXX", "XXX...XXX", ".XXX.XXX.", "..XXXXX.."],
         ["...X.....", "...XX....", "...XXX...", ".X.XXXX..", ".XXXXXXX.", "XXXXXXXX.", "XXXX.XXXX", "XXX...XXX", "XXX...XXX", ".XXX.XXX.", "..XXXXX.."]]


def flame(cx, top, ink, cell=2):
    """A tiny pixel flame that flickers between two shapes."""
    out = []
    for i, bitmap in enumerate(FLAME):
        px = "".join(f'<rect x="{cx - 9 * cell / 2 + c * cell:.1f}" y="{top + r * cell:.1f}" width="{cell}" height="{cell}"/>'
                     for r, row in enumerate(bitmap) for c, ch in enumerate(row) if ch == "X")
        vals = "1;0" if i == 0 else "0;1"
        out.append(f'<g fill="{ink}" opacity="{1 - i}">{px}<animate attributeName="opacity" values="{vals}" dur="0.7s" '
                   f'calcMode="discrete" repeatCount="indefinite"/></g>')
    return "".join(out)


def card_streak(s, ink):
    w, h = WIDTH, 168
    total = sum(s["days"].values())
    cur, cur_rng, best, best_rng = streaks(s["days"], s["today"])
    rng = lambda r: f"{r[0].strftime('%d %b')} - {r[1].strftime('%d %b %Y')}" if r else "start one today"  # noqa: E731
    b = [frame(w, h, ink)]
    b.append(f'<path d="M280.5 34V{h - 34}M560.5 34V{h - 34}" stroke="{ink}" stroke-opacity="0.2"/>')
    for cx, num, label, sub in ((140, f"{total:,}", "TOTAL CONTRIBUTIONS", f"since {s['created'].strftime('%d %b %Y')}"),
                                (700, f"{best:,}", "LONGEST STREAK", rng(best_rng))):
        b.append(tp.text(num, "mono7", 36, cx, 78, ink, anchor="middle") + cap(label, cx, 110, ink) + small(sub, cx, 132, ink))
    # centre: ring with a gap at the top where the flame sits
    cx, cy, r = 420, 70, 40
    circ = 2 * math.pi * r
    gap = circ * 50 / 360
    track = circ - gap
    part = track * (0 if not cur else max(0.05, min(1.0, cur / max(best, 1))))
    turn = f'transform="rotate({-90 + 25} {cx} {cy})"'
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{ink}" stroke-opacity="0.2" stroke-width="3" '
             f'stroke-dasharray="{track:.1f} {gap:.1f}" {turn}/>')
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{ink}" stroke-width="3" stroke-dasharray="{part:.1f} {circ:.1f}" {turn}>'
             f'<animate attributeName="stroke-dasharray" values="0 {circ:.1f};{part:.1f} {circ:.1f}" dur="1.4s" fill="freeze" '
             f'calcMode="spline" keyTimes="0;1" keySplines="0.2 0.8 0.2 1"/></circle>')
    b.append(flame(cx, cy - r - 15, ink))
    b.append(tp.text(f"{cur:,}", "mono7", 28, cx, cy + 10, ink, anchor="middle"))
    b.append(cap("CURRENT STREAK", cx, 134, ink, op=1) + small(rng(cur_rng), cx, 152, ink))
    return svg(w, h, "".join(b), f"Total contributions {total}, current streak {cur} days, longest streak {best} days")


def card_activity(s, ink, stamp):
    w, h = WIDTH, 240
    n = ACTIVITY_DAYS
    dates = [s["today"] - dt.timedelta(days=n - 1 - i) for i in range(n)]
    vals = [s["days"].get(d, 0) for d in dates]
    step = math.ceil(max(max(vals), 4) / 4)
    vmax = step * 4
    x0, x1, y0, y1 = 58, w - 26, 62, 186
    pts = [(x0 + i * (x1 - x0) / (n - 1), y1 - v / vmax * (y1 - y0)) for i, v in enumerate(vals)]
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    area = f"{line}L{x1} {y1}L{x0} {y1}Z"
    # the fill is a dot screen that thins out toward the baseline, like a dithered gradient
    bands = ((2, y0 - 6, y0 + (y1 - y0) * 0.34), (3, y0 + (y1 - y0) * 0.34, y0 + (y1 - y0) * 0.68), (5, y0 + (y1 - y0) * 0.68, y1))
    defs = f'<clipPath id="area"><path d="{area}"/></clipPath>'
    fill = ""
    for pitch, ya, yb in bands:
        defs += (f'<pattern id="d{pitch}" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse">'
                 f'<rect width="1" height="1" fill="{ink}"/></pattern>')
        fill += f'<rect x="{x0}" y="{ya:.1f}" width="{x1 - x0}" height="{yb - ya:.1f}" fill="url(#d{pitch})"/>'
    b = [frame(w, h, ink)]
    b.append(cap("CONTRIBUTIONS", 24, 34, ink, op=1, anchor="start") + cap("LAST 30 DAYS", 138, 34, ink, op=0.5, anchor="start"))
    b.append(cap(f"{sum(vals):,} TOTAL", w - 24, 34, ink, anchor="end"))
    for k in range(5):
        y = y1 - k * (y1 - y0) / 4
        b.append(f'<path d="M{x0} {y:.1f}H{x1}" stroke="{ink}" stroke-opacity="{0.3 if k == 0 else 0.13}" '
                 + ('' if k == 0 else 'stroke-dasharray="2 5"') + "/>" + small(str(k * step), x0 - 12, y + 3.5, ink, anchor="end"))
    for i in range(0, n, 5):
        b.append(small(dates[i].strftime("%d %b"), pts[i][0], y1 + 22, ink))
    b.append(f'<g clip-path="url(#area)" opacity="0">{fill}<animate attributeName="opacity" values="0;0;1" keyTimes="0;0.7;1" '
             f'dur="2s" fill="freeze"/></g>')
    b.append(f'<path d="{line}" stroke="{ink}" stroke-width="1.6" stroke-linejoin="round" pathLength="1" stroke-dasharray="1 1">'
             f'<animate attributeName="stroke-dashoffset" values="1;0" dur="1.6s" fill="freeze" calcMode="spline" keyTimes="0;1" '
             f'keySplines="0.3 0.6 0.2 1"/></path>')
    for x, y in pts:
        b.append(f'<rect x="{x - 1.5:.1f}" y="{y - 1.5:.1f}" width="3" height="3" fill="{ink}"/>')
    lx, ly = pts[-1]
    b.append(f'<rect x="{lx - 4:.1f}" y="{ly - 4:.1f}" width="8" height="8" stroke="{ink}" stroke-width="1.2">'
             f'<animate attributeName="opacity" values="1;0" dur="1.2s" calcMode="discrete" repeatCount="indefinite"/></rect>')
    b.append(small(stamp, w - 24, h - 13, ink, op=0.4, anchor="end"))
    return svg(w, h, "".join(b), f"{sum(vals)} contributions in the last {n} days", defs)


def placeholder(w, h, label, ink):
    b = [frame(w, h, ink), cap(label, w / 2, h / 2 - 4, ink, op=1), small("syncing with GitHub", w / 2, h / 2 + 16, ink)]
    b.append(f'<rect x="{w / 2 - 6}" y="{h / 2 + 28}" width="12" height="3" fill="{ink}">'
             f'<animate attributeName="x" values="{w / 2 - 60};{w / 2 + 48};{w / 2 - 60}" dur="1.8s" repeatCount="indefinite"/></rect>')
    return svg(w, h, "".join(b), f"{label}: syncing")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Pjekpo"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "assets", "generated"))
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--placeholder", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    s = None
    if not a.placeholder:
        if a.demo:
            s = demo()
        else:
            token = os.environ.get("GITHUB_TOKEN")
            if not token:
                sys.exit("GITHUB_TOKEN is not set")
            s = fetch(a.user, token)        # raises before anything is written, so the old cards survive a failed run
    for theme in THEMES:
        ink = INK[theme]
        if s is None:
            cards = {"streak": placeholder(WIDTH, 168, "STREAK", ink), "activity": placeholder(WIDTH, 240, "CONTRIBUTIONS", ink)}
        else:
            cards = {"streak": card_streak(s, ink),
                     "activity": card_activity(s, ink, "updated " + s["today"].strftime("%d %b %Y").lower())}
        for name, content in cards.items():
            with open(os.path.join(a.out, f"{name}-{theme}.svg"), "w", encoding="utf-8") as fh:
                fh.write(content)
    print("wrote streak + activity (dark, light) to", a.out)


if __name__ == "__main__":
    main()
