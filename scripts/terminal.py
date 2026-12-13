#!/usr/bin/env python3
"""Draw the terminal dashboard at the top of the profile README as one animated SVG.

Runs once a day in GitHub Actions (.github/workflows/terminal.yml). It reads the
public contribution calendar, plays the sweep snake once and writes every move as
CSS animation, so the image moves on GitHub without any outside service.

    GITHUB_TOKEN=... python scripts/terminal.py U-LF dist/terminal.svg

Set CALENDAR_JSON to a saved GraphQL response to draw without calling the API.
Only the standard library is used.
"""
import datetime as dt
import html
import json
import os
import pathlib
import sys
import urllib.request

LOGIN, OUT = sys.argv[1], pathlib.Path(sys.argv[2])
HERE = pathlib.Path(__file__).resolve().parent
LOGOS = json.loads((HERE / "logos.json").read_text(encoding="utf-8"))  # simple-icons, CC0

# ---------------------------------------------------------------- content
ROLE = "game developer"
MOTTO_SHORT = "automate it the 2nd time"
MOTTO = "I automate the things I'm too lazy to do."
AUTOMATIONS = [  # name, in -> out, colour, status, pulsing
    ("stellaris-overseer", "save file → dashboard", "g", "watching", True),
    ("controller-manager", "keyboard → 4 gamepads", "g", "ready", True),
    ("forest-fire-sim", "wind + trees → wildfire", "y", "burning", True),
    ("openfront #4640", "40 clicks → 1", "m", "merged", False),
    ("busywork", "chores → nothing", "r", "killed", False),
]
LOG = [  # colour, line
    ("c", "overseer  save parsed: 2311.04.01 · 0 alerts"),
    ("g", "gamepad   virtual pad #2 connected (xinput)"),
    ("y", "firesim   tick 4,812 · 31,904 trees burning"),
    ("m", 'chores    "check 300 steam profiles" → automated'),
    ("g", "git       pushed 3 commits · streak {streak} weeks"),
    ("m", "openfront stack buy: 39 clicks saved"),
    ("c", "overseer  war forecast: you would lose. maybe don't."),
    ("y", "firesim   wind shift NE · humidity 18%"),
    ("r", 'chores    "do it by hand" → declined'),
]
LANGS = [  # status-bar logos: logo, colour
    ("rust", "#e8a477"), ("python", "#6aa6e0"), ("godotengine", "#6fb3e8"), ("cplusplus", "#659ad2"),
    ("typescript", "#5a9fe6"), ("javascript", "#f7df1e"), ("postgresql", "#7d9cf0"),
]

# ---------------------------------------------------------------- data
QUERY = """query($login:String!){user(login:$login){createdAt contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount}}}}}}"""


def fetch():
    if os.environ.get("CALENDAR_JSON"):
        return json.loads(pathlib.Path(os.environ["CALENDAR_JSON"]).read_text(encoding="utf-8"))
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-terminal"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body


user = fetch()["data"]["user"]
cal = user["contributionsCollection"]["contributionCalendar"]
weeks = [w["contributionDays"] for w in cal["weeks"]]
COLS = len(weeks)
cells = {}  # (column, row) -> (date, count)
for x, days in enumerate(weeks):
    for d in days:
        cells[(x, d["weekday"])] = (dt.date.fromisoformat(d["date"]), d["contributionCount"])
TOTAL = cal["totalContributions"]

active = [sum(d["contributionCount"] for d in w) > 0 for w in weeks]
streak, i = 0, len(active) - 1
if i >= 0 and not active[i]:
    i -= 1  # this week is not over yet
while i >= 0 and active[i]:
    streak, i = streak + 1, i - 1
best = run = 0
for a in active:
    run = run + 1 if a else 0
    best = max(best, run)

now = dt.datetime.now(dt.timezone.utc)
joined = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))


def anniversary(k):
    try:
        return joined.replace(year=joined.year + k)
    except ValueError:  # joined on 29 February
        return joined.replace(year=joined.year + k, day=28)


years = now.year - joined.year
if anniversary(years) > now:
    years -= 1
up_days = (now - anniversary(years)).days
total_days = (now - joined).days


def level(n):
    return 0 if n == 0 else 1 if n <= 2 else 2 if n <= 5 else 3 if n <= 9 else 4


# ---------------------------------------------------------------- look
W, H = 900, 580
FONT = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono','DejaVu Sans Mono',monospace"
BG, FG, DIM, LN, LN2, BAR = "#0b0e14", "#bfbdb6", "#565b66", "#232834", "#2c3340", "#1a1f29"
COL = {"c": "#59c2ff", "y": "#ffb454", "g": "#aad94c", "r": "#f07178", "m": "#d2a6ff"}
GREENS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
HEAD, TAIL = "#73d0ff", "#c792ea"
CELL, BOX = 16, 13
STEP = 0.065  # seconds per snake move
GX, GY = (W - COLS * CELL) / 2, 236
R1, R2, R3, SB = 200, 400, 556, 580  # row edges


def esc(s):
    return html.escape(s, quote=False)


def text(x, y, *parts, size=None, anchor=None, cls=None, style=None):
    inner = "".join(f'<tspan class="{p[0]}">{esc(p[1])}</tspan>' if isinstance(p, tuple) else esc(p) for p in parts)
    attrs = (f' font-size="{size}"' if size else "") + (f' text-anchor="{anchor}"' if anchor else "")
    attrs += (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "")
    return f'<text x="{x:g}" y="{y:g}"{attrs}>{inner}</text>'


def prompt(x, y, cmd, *more):
    return text(x, y, ("d", "~ "), ("g", "$ "), ("d", cmd), *more)


def mix(a, b, t):
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(u + (v - u) * t):02x}" for u, v in zip(pa, pb))


def pct(steps, total):
    return f"{steps / total * 100:.4f}".rstrip("0").rstrip(".") + "%"


PIX = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "y": ["00000", "00000", "10001", "10001", "01111", "00001", "01110"],
    "d": ["00001", "00001", "01101", "10011", "10001", "10001", "01111"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    " ": ["00000"] * 7,
}


def pixels(s, x, y, px):
    """Path data for text in a 5x7 pixel font, one sub-path per horizontal run."""
    d = []
    for n, ch in enumerate(s):
        for r, row in enumerate(PIX[ch]):
            c = 0
            while c < 5:
                if row[c] == "1":
                    e = c
                    while e < 5 and row[e] == "1":
                        e += 1
                    d.append(f"M{x + (n * 6 + c) * px:g} {y + r * px:g}h{(e - c) * px:g}v{px:g}h-{(e - c) * px:g}z")
                    c = e
                else:
                    c += 1
    return "".join(d)


css, body, defs = [], [], []

# ---------------------------------------------------------------- frame and panes
defs.append(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="10"/></clipPath>')
body.append(f'<g clip-path="url(#frame)"><rect width="{W}" height="{H}" fill="{BG}"/>')
body.append(f'<path d="M0 {R1}H{W}M0 {R2}H{W}M0 {R3}H{W}M372 0V{R1}M540 {R2}V{R3}" stroke="{LN}" fill="none"/>')

# neofetch
LOGO = ["██╗   ██╗██╗     ███████╗", "██║   ██║██║     ██╔════╝", "██║   ██║██║     █████╗",
        "██║   ██║██║     ██╔══╝", "╚██████╔╝███████╗██║", " ╚═════╝ ╚══════╝╚═╝"]
body.append(prompt(14, 28, "neofetch"))
for dx, colour in ((2, "#1f5f8b"), (0, COL["c"])):
    runs = []
    for r, row in enumerate(LOGO):
        c = 0
        while c < len(row):
            if row[c] == "█":
                e = c
                while e < len(row) and row[e] == "█":
                    e += 1
                runs.append(f"M{14 + c * 7 + dx} {40 + r * 9 + dx}h{(e - c) * 7}v9h-{(e - c) * 7}z")
                c = e
            else:
                c += 1
    body.append(f'<path d="{"".join(runs)}" fill="{colour}"/>')
for n, (k, v, c) in enumerate([("role", ROLE, ""), ("motto", MOTTO_SHORT, "c"),
                               ("uptime", f"up {total_days:,} days", ""), ("streak", f"{streak} weeks, best {best}", "")]):
    body.append(text(14, 120 + n * 18, ("y", k)) + text(78, 120 + n * 18, (c, v) if c else v))

# automations
body.append(prompt(386, 28, "watch automations"))
body.append(text(386, 50, ("d", "NAME")) + text(532, 50, ("d", "IN → OUT")) + text(750, 50, ("d", "STATUS")))
for n, (name, io, c, status, pulse) in enumerate(AUTOMATIONS):
    y = 68 + n * 18
    anim = f' class="p" style="animation-delay:{n * .4:g}s"' if pulse else (' opacity=".5"' if c == "r" else "")
    body.append(text(386, y, name) + text(532, y, ("d", io)))
    body.append(f'<circle cx="754" cy="{y - 4}" r="4" fill="{COL[c]}"{anim}/>' + text(764, y, (c, status)))
body.append(prompt(386, 166, "cat motto") + text(386, 184, ("c", MOTTO)))

# ---------------------------------------------------------------- the snake
path = [(0, -3), (0, -2), (0, -1)]  # enters from above the grid
for x in range(COLS):
    path += [(x, r) for r in (range(7) if x % 2 == 0 else range(6, -1, -1))]
LAST = len(path) - 1  # last grid cell on the path
eat_at, appear, length = {}, {0: 0, 1: 0, 2: 0}, 3
for t in range(1, LAST - 1):  # the head is on path[t + 2] after move t
    pos = path[t + 2]
    if cells.get(pos, (None, 0))[1] > 0:
        eat_at[pos] = t
        appear[length] = t
        length += 1
FINAL = length
ex, ey = path[-1]
down = (COLS - 1) % 2 == 0
path += [(ex, ey + (i if down else -i)) for i in range(1, FINAL + 6)]  # leaves the grid after the year
CYCLE = LAST + FINAL  # moves before everything restarts; the whole snake is off the grid by then
DUR = f"{CYCLE * STEP:.3f}s"


def centre(p):
    return GX + p[0] * CELL + CELL / 2, GY + p[1] * CELL + CELL / 2


# movement: segment k sits on path[t + 2 - k] after move t, so every segment replays the
# head's track with a delay of (k - 2) moves; only corners need keyframes
stops = [0]
for j in range(1, CYCLE):
    a, b, c = path[j - 1], path[j], path[j + 1]
    if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
        stops.append(j)
stops.append(CYCLE)
css.append("@keyframes mv{" + "".join(
    f"{pct(j, CYCLE)}{{transform:translate({centre(path[j])[0]:g}px,{centre(path[j])[1]:g}px)}}" for j in stops) + "}")
turns, last_dir = [], None
for j in range(1, CYCLE + 1):
    d = (path[j][0] - path[j - 1][0], path[j][1] - path[j - 1][1])
    if d != last_dir:
        turns.append((j - 1, {(1, 0): 0, (0, 1): 90, (-1, 0): 180, (0, -1): -90}[d]))
        last_dir = d
css.append("@keyframes rot{" + "".join(f"{pct(j, CYCLE)}{{transform:rotate({a}deg)}}" for j, a in turns)
           + f"100%{{transform:rotate({turns[-1][1]}deg)}}}}")

# the calendar; a day turns empty when the head reaches it
grid = []
for (x, y), (_, n) in sorted(cells.items()):
    lv = level(n)
    attrs = ""
    if (x, y) in eat_at:
        name = f"e{x}_{y}"
        css.append(f"@keyframes {name}{{0%{{fill:{GREENS[lv]}}}{pct(eat_at[(x, y)], CYCLE)},100%{{fill:{GREENS[0]}}}}}")
        attrs = f' style="animation:{name} {DUR} step-end infinite"'
    grid.append(f'<rect x="{GX + x * CELL + 1.5:g}" y="{GY + y * CELL + 1.5:g}" width="{BOX}" height="{BOX}" rx="3" fill="{GREENS[lv]}"{attrs}/>')
body.append(prompt(14, 224, "./snake --eat ~/contributions --mode=sweep", ("d", f"   # {TOTAL:,} this year")))
body.append("<g>" + "".join(grid) + "</g>")

defs.append(f'<clipPath id="board"><rect x="{GX - 3:g}" y="{GY - 3}" width="{COLS * CELL + 6}" height="{7 * CELL + 6}"/></clipPath>')
seg = []
for k in range(FINAL - 1, -1, -1):
    u = k / max(1, FINAL - 1)
    size = CELL * (0.9 - 0.34 * u)
    anims = [f"mv {DUR} linear {(k - 2) * STEP:.3f}s infinite"]
    if k >= 3:
        css.append(f"@keyframes v{k}{{0%{{opacity:0}}{pct(appear[k], CYCLE)},100%{{opacity:1}}}}")
        anims.append(f"v{k} {DUR} step-end infinite")
    square = f'<rect x="{-size / 2:.2f}" y="{-size / 2:.2f}" width="{size:.2f}" height="{size:.2f}" rx="3" fill="{HEAD if k == 0 else mix(HEAD, TAIL, u)}"/>'
    if k == 0:
        eyes = "".join(f'<circle cx="2.2" cy="{s * 3.2}" r="1.9" fill="#fff"/><circle cx="2.9" cy="{s * 3.2}" r="1" fill="{BG}"/>' for s in (-1, 1))
        seg.append(f'<g style="animation:{anims[0]}">{square}<g style="animation:rot {DUR} step-end {(k - 2) * STEP:.3f}s infinite">{eyes}</g></g>')
    else:
        seg.append(f'<g style="animation:{", ".join(anims)}">{square}</g>')
body.append(f'<g class="snake" clip-path="url(#board)">{"".join(seg)}</g>')

# month ruler: what has been eaten from each month so far, lit once the month is finished
RY = GY + 7 * CELL + 6
months = []
for (x, y), (day, n) in sorted(cells.items(), key=lambda kv: kv[1][0]):
    if not months or day.day == 1:
        months.append({"name": day.strftime("%b"), "x": x, "events": []})
    if (x, y) in eat_at:
        months[-1]["events"].append((eat_at[(x, y)], n))
for m, mo in enumerate(months):
    px = GX + mo["x"] * CELL + 1
    ev = sorted(mo["events"])
    done = ev[-1][0] if ev else None
    if done is not None:
        css.append(f"@keyframes mn{m}{{0%{{fill:{DIM}}}{pct(done, CYCLE)},100%{{fill:{FG}}}}}"
                   f"@keyframes mt{m}{{0%{{stroke:{LN2}}}{pct(done, CYCLE)},100%{{stroke:{COL['g']}}}}}")
    a1 = f' style="animation:mt{m} {DUR} step-end infinite"' if ev else ""
    a2 = f"animation:mn{m} {DUR} step-end infinite" if ev else None
    body.append(f'<path d="M{px:g} {RY}v28" stroke="{LN2}"{a1}/>' + text(px + 4, RY + 11, ("d", mo["name"]) if not ev else mo["name"], size=11, style=a2, cls="d" if ev else None))
    values, total = [(0, 0)], 0
    for t, n in ev:
        total += n
        values.append((t, total))
    for i, (start, v) in enumerate(values):
        last = i == len(values) - 1
        if len(values) == 1:
            body.append(text(px + 4, RY + 25, str(v), size=11))
            continue
        frames = [f"0%{{opacity:{1 if i == 0 else 0}}}"]
        if i:
            frames.append(f"{pct(start, CYCLE)}{{opacity:1}}")
        frames.append(f"{pct(values[i + 1][0], CYCLE)},100%{{opacity:0}}" if not last else "100%{opacity:1}")
        css.append(f"@keyframes m{m}_{i}{{{''.join(frames)}}}")
        style = f"animation:m{m}_{i} {DUR} step-end infinite" + ("" if last else ";opacity:0")
        body.append(text(px + 4, RY + 25, str(v), size=11, cls="g" if last else None, style=style))

# ---------------------------------------------------------------- log and uptime
body.append(prompt(14, R2 + 24, "tail -f ~/ulf.log"))
defs.append(f'<clipPath id="logclip"><rect x="0" y="{R2 + 31}" width="540" height="{R3 - R2 - 47}"/></clipPath>')
lines = []
for rep in range(2):
    for n, (c, line) in enumerate(LOG):
        y = R2 + 46 + (rep * len(LOG) + n) * 18
        stamp = f"[{9 + n // 4:02d}:{(n * 13 + 12) % 60:02d}] "
        lines.append(text(14, y, ("d", stamp), (c, line.format(streak=streak))))
css.append(f"@keyframes scroll{{to{{transform:translateY(-{len(LOG) * 18}px)}}}}")
body.append(f'<g clip-path="url(#logclip)"><g style="animation:scroll 26s linear infinite">{"".join(lines)}</g></g>')

body.append(prompt(554, R2 + 24, "uptime --since-joining"))
body.append(f'<path d="{pixels(f"{years}y {up_days}d", 554, R2 + 40, 5)}" fill="{COL["g"]}"/>')
jx = 554 + len(f"{years}y {up_days}d") * 30 + 12
body.append(text(jx, R2 + 52, ("d", "joined"), size=11) + text(jx, R2 + 67, ("d", f"{joined.day} {joined.strftime('%b %Y')}"), size=11))
body.append(text(554, R2 + 104, ("d", "you have been reading this for"), size=11))
CY = R2 + 113
defs.append(f'<clipPath id="clock"><rect x="550" y="{CY}" width="200" height="21"/></clipPath>')
css.append("@keyframes t10{to{transform:translateY(-240px)}}@keyframes t6{to{transform:translateY(-144px)}}")
clock = [f'<path d="{pixels("0", 554, CY, 3)}"/>']
for n, (digits, secs) in enumerate([(10, 36000), (6, 3600), (10, 600), (6, 60), (10, 10)]):
    x = 554 + [1, 3, 4, 6, 7][n] * 18
    stack = "".join(pixels(str(v), x, CY + v * 24, 3) for v in range(digits))
    clock.append(f'<path d="{stack}" style="animation:t{digits} {secs}s steps({digits}) infinite"/>')
clock.append(f'<path d="{pixels(":", 554 + 2 * 18, CY, 3)}{pixels(":", 554 + 5 * 18, CY, 3)}"/>')
body.append(f'<g clip-path="url(#clock)" fill="{COL["y"]}">{"".join(clock)}</g>')

# ---------------------------------------------------------------- status bar
body.append(f'<rect y="{R3}" width="{W}" height="{SB - R3}" fill="{BAR}"/>')
body.append(f'<rect x="10" y="{R3 + 5}" width="30" height="15" fill="{COL["g"]}"/>' + text(14, R3 + 16, ("k", "ulf")))
body.append(text(46, R3 + 16, "0:dash* 1:games 2:tools"))
for n, (logo, colour) in enumerate(LANGS):
    body.append(f'<path transform="translate({236 + n * 21} {R3 + 5}) scale(.5833)" fill="{colour}" d="{LOGOS[logo]}"/>')
body.append(text(W - 10, R3 + 16, ("d", f"updated {now.day} {now.strftime('%b %Y')}"), anchor="end"))
body.append("</g>")
body.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="none" stroke="{LN}"/>')

# ---------------------------------------------------------------- write
style = (f"text{{font-family:{FONT};font-size:12.5px;fill:{FG};white-space:pre}}"
         f".d{{fill:{DIM}}}.k{{fill:{BG}}}" + "".join(f".{k}{{fill:{v}}}" for k, v in COL.items())
         + ".p{animation:pulse 1.6s infinite}@keyframes pulse{50%{opacity:.3}}"
         + "".join(css)
         + "@media (prefers-reduced-motion:reduce){*{animation:none!important}.snake{display:none}}")
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">'
       f'<title id="t">ULF: game developer</title>'
       f'<desc id="d">A terminal dashboard. {MOTTO} A snake sweeps through {TOTAL:,} contributions from the past year, '
       f'month by month, and a log of automations scrolls past.</desc>'
       f"<style>{style}</style><defs>{''.join(defs)}</defs>{''.join(body)}</svg>")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(svg, encoding="utf-8")
print(f"wrote {OUT} ({len(svg) / 1024:.0f} KB): {TOTAL} contributions, snake grows to {FINAL}, loop {CYCLE * STEP:.1f}s")
