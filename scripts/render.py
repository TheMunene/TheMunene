"""Render the profile graphics in assets/ from data/.

python3 scripts/render.py            redraw from the saved data
python3 scripts/render.py --refresh  fetch contribution counts first (needs GITHUB_TOKEN)

Every graphic has a wide and a narrow version; the README picks one by screen width.
"""
import base64
import datetime as dt
import json
import os
import pathlib
import random
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, OUT, DATA = ROOT / "assets/src", ROOT / "assets", ROOT / "data"
LOGIN, FIRST_YEAR = "TheMunene", 2023

INK, SOFT, WHITE, MUTE = "#111310", "#262a22", "#f6f7ee", "#b3b8a6"
LIME, CLAY = "#c7d300", "#c2694b"
DIGIT, COMMA = 0.515, 0.251  # widths in the display font, in ems


def b64(name):
    return base64.b64encode((SRC / name).read_bytes()).decode()


def svg(w, h, title, body, css=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">
<title>{title}</title>
<style>
@font-face{{font-family:D;src:url(data:font/woff2;base64,{b64("display.woff2")})}}
@font-face{{font-family:T;font-weight:400 700;src:url(data:font/woff2;base64,{b64("text.woff2")})}}
text{{font-family:T,"Helvetica Neue",Arial,sans-serif;fill:{WHITE}}}
.d{{font-family:D,Impact,"Arial Narrow",sans-serif;font-weight:900}}
.m{{fill:{MUTE}}}.l{{fill:{LIME}}}.b{{font-weight:600}}.e{{text-anchor:end}}.c{{text-anchor:middle}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs><clipPath id="frame"><rect width="{w}" height="{h}" rx="14"/></clipPath></defs>
<g clip-path="url(#frame)"><rect width="{w}" height="{h}" fill="{INK}"/>
{body}
</g></svg>
"""


def text(x, y, s, size, cls="", extra=""):
    s = s.replace("&", "&amp;")
    return f'<text x="{x}" y="{y}" font-size="{size}" class="{cls}" {extra}>{s}</text>'


def slant(x, w, h, fill, cls="", lean=0.32):
    """A full-height stripe leaning right, like the livery on a matatu."""
    k = h * lean
    return f'<path class="{cls}" fill="{fill}" d="M{x + k:.0f} 0h{w}L{x + w} {h}H{x}z"/>'


# Pictures the banner cycles through: name in shapes.json, caption, colour.
SHAPES = [
    ("ai", "AI", LIME), ("openai", "ChatGPT", WHITE), ("claude", "Claude", "#e08a68"), ("typescript", "TypeScript", "#4a9be8"),
    ("javascript", "JavaScript", "#f7df1e"), ("python", "Python", "#5b9fd6"), ("php", "PHP", "#9aa3dc"), ("react", "React", "#61dafb"),
    ("nextdotjs", "Next.js", WHITE), ("vuedotjs", "Vue", "#4fc08d"), ("nuxtdotjs", "Nuxt", "#00dc82"), ("laravel", "Laravel", "#ff5a4c"),
    ("nodedotjs", "Node.js", "#6cbf5a"), ("electron", "Electron", "#7fd3e6"), ("html5", "HTML", "#f0693f"), ("css3", "CSS", "#4a9be8"),
    ("database", "SQL", WHITE), ("docker", "Docker", "#3fa2f5"), ("bug", "1 free bug", CLAY),
]
HOLD = 2.6  # seconds per picture


def digits(x0, y0, cols, rows, cw, ch, left, top, caption):
    """A field of characters with light falling through it. Cells light up to draw each of
    SHAPES in turn. left and top place the pictures, in cells."""
    rnd = random.Random(17)
    art = json.loads((SRC / "shapes.json").read_text())
    grid = [[rnd.choice("0123456789" * 3 + "abcdefx+=<>*%") for _ in range(cols)] for _ in range(rows)]

    def glyphs(cells):
        out = ""
        for j in range(rows):
            row = [i for i in range(cols) if (i, j) in cells]
            if row:
                xs = " ".join(f"{x0 + (i + .5) * cw:.4g}" for i in row)
                chars = "".join(grid[j][i] for i in row).replace("<", "&lt;").replace(">", "&gt;")
                out += f'<text x="{xs}" y="{y0 + (j + .8) * ch:.4g}">{chars}</text>'
        return out

    every = {(i, j) for i in range(cols) for j in range(rows)}
    drops = "".join(
        f'<rect class="rain" x="{x0 + i * cw:g}" y="{y0 - 150}" width="{cw}" height="150" fill="url(#fall)" '
        f'style="animation-duration:{rnd.uniform(3, 7):.1f}s;animation-delay:-{rnd.uniform(0, 7):.1f}s"/>' for i in range(cols))
    body = (f'<linearGradient id="fall" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="rain" maskUnits="userSpaceOnUse" x="{x0}" y="{y0}" width="{cols * cw}" height="{rows * ch}">{drops}</mask>'
            f'<g class="g" style="--c:#3c4234">{glyphs(every)}</g><g class="g" style="--c:#98a31c" mask="url(#rain)">{glyphs(every)}</g>')
    for n, (name, label, colour) in enumerate(SHAPES):
        cells = [(left + i, top + j) for j, row in enumerate(art[name]) for i, c in enumerate(row) if c == "#"]
        rnd.shuffle(cells)
        for k in range(5):
            part = set(cells[k::5])
            tiles = "".join(f"M{x0 + i * cw:.4g} {y0 + j * ch:.4g}h{cw - .7:.3g}v{ch - .7:.3g}h-{cw - .7:.3g}z" for i, j in sorted(part))
            body += f'<g class="g shape s{n}" style="--c:{INK};animation-delay:{n * HOLD + k * .07:.2f}s"><path fill="{colour}" d="{tiles}"/>{glyphs(part)}</g>'
        x, y, size = caption
        body += (f'<text class="d e shape s{n}" x="{x}" y="{y}" font-size="{size}" '
                 f'style="animation-delay:{n * HOLD + .15:.2f}s;fill:{colour};stroke:{INK};stroke-width:10;stroke-linejoin:round;paint-order:stroke">{label}</text>')
    return body


def hero(narrow):
    loop = HOLD * len(SHAPES)
    at = lambda sec: f"{100 * sec / loop:.2f}%"
    css = f"""@keyframes shape{{0%{{opacity:0}}{at(.25)},{at(HOLD - .2)}{{opacity:1}}{at(HOLD + .05)},100%{{opacity:0}}}}
.shape{{opacity:0;animation:shape {loop:g}s linear infinite}}
.g text{{font-size:{8.6 if narrow else 10.5}px}}""" + """
@keyframes drive{from{transform:translateX(110%)}to{transform:none}}
@keyframes rise{from{transform:translateY(18px);opacity:0}to{transform:none;opacity:1}}
@keyframes rain{to{transform:translateY(620px)}}
.s{animation:drive .9s cubic-bezier(.16,1,.3,1) both}.s3{animation-delay:.08s}
.r{animation:rise .6s cubic-bezier(.16,1,.3,1) .6s both}
.g text{fill:var(--c);font-weight:600;text-anchor:middle}
.rain{animation:rain 5s linear infinite}
@media (prefers-reduced-motion:reduce){.s0{opacity:1}}"""
    joke = ("I build systems for a living.", "The bugs are complimentary 🐛")
    if narrow:
        w, h = 400, 580
        body = (
            '<clipPath id="p"><path d="M96 0H400V300H0z"/></clipPath>'
            f'<g clip-path="url(#p)">{digits(0, 0, 48, 30, 8.4, 10, 16, 2, (384, 286, 30))}</g>'
            f'<path class="s" fill="{LIME}" d="M66 0H96L0 300H-30z"/><path class="s s3" fill="{CLAY}" d="M50 0H60L-36 300H-46z"/>'
            f'<rect y="300" width="400" height="280" fill="{INK}"/>'
            + text(22, 396, "JOSPHAT", 104, "d") + text(22, 486, "MUNENE", 104, "d l")
            + '<g class="r">' + text(24, 524, joke[0], 22, "b") + text(24, 552, joke[1], 22, "b l") + "</g>"
        )
    else:
        w, h = 1000, 440
        body = (
            f'<clipPath id="p"><path d="M{600 + 440 * .32:.0f} 0H1000V440H600z"/></clipPath>'
            f'<g clip-path="url(#p)">{digits(595, 0, 41, 37, 10, 12, 12, 5, (974, 408, 42))}</g>'
            + slant(556, 44, h, LIME, "s") + slant(528, 14, h, CLAY, "s s3")
            + text(44, 180, "JOSPHAT", 160, "d") + text(44, 322, "MUNENE", 160, "d l")
            + '<g class="r">' + text(48, 374, joke[0], 25, "b") + text(48, 406, joke[1], 25, "b l") + "</g>"
        )
    return svg(w, h, "Josphat Munene. " + joke[0] + " " + joke[1], body, css)


def counter(x, y, n, size):
    """The total as an odometer: each digit rolls to its value, rests, then counts again."""
    out, top = "", y - size * .84
    for i, c in enumerate(f"{n:,}"):
        if c == ",":
            out += text(round(x, 1), y, c, size, "d l")
            x += size * COMMA
            continue
        reel = "".join(text(round(x + size * DIGIT / 2, 1), round(y - k * size, 1), str((int(c) - k) % 10), size, "d l c") for k in range(11))
        out += (f'<svg x="0" y="{top:.1f}" width="1000" height="{size * .94:.1f}" viewBox="0 {top:.1f} 1000 {size * .94:.1f}">'
                f'<g class="reel" style="--roll:{size * 10}px;animation-delay:{i * .12:.2f}s">{reel}</g></svg>')
        x += size * DIGIT
    return out


def plural(n):
    return f"{n} day" + ("" if n == 1 else "s")


def activity(narrow):
    a = json.loads((DATA / "activity.json").read_text())
    months, total = a["months"], a["total"]
    css = """@keyframes up{0%{transform:scaleY(0);animation-timing-function:cubic-bezier(.16,1,.3,1)}5%,98%{transform:none}100%{transform:scaleY(0)}}
@keyframes roll{0%{transform:translateY(0);animation-timing-function:cubic-bezier(.2,.8,.2,1)}8%,100%{transform:translateY(var(--roll))}}
.w{transform-box:fill-box;transform-origin:bottom;animation:up 20s infinite both}
.reel{animation:roll 20s infinite both}"""
    w, h, pad = (400, 640, 22) if narrow else (1000, 470, 44)
    body = counter(pad, 96 if narrow else 130, total, 96 if narrow else 130)
    body += text(pad + 2, 132 if narrow else 176, "contributions in the last year", 17 if narrow else 20)
    best = dt.date.fromisoformat(a["best_day"][0])
    stats = [(plural(a["streak"]), "current streak"), (plural(a["longest"]), "longest streak"),
             (f'{a["best_day"][1]} in a day', f"record, {best.strftime('%-d %b %Y')}"), (a["weekday"], "busiest weekday")]
    x0, y0, cw, rh = (pad, 192, 186, 70) if narrow else (470, 78, 262, 84)
    for i, (big, small) in enumerate(stats):
        x, y = x0 + i % 2 * cw, y0 + i // 2 * rh
        body += text(x, y, big.upper(), 34 if narrow else 44, "d") + text(x, y + 22, small, 15 if narrow else 16, "m")
    base, tall = (584, 220) if narrow else (410, 148)
    step = (w - 2 * pad) / len(months)
    ranked = sorted((n for _, n in months), reverse=True)
    for i, (m, n) in enumerate(months):
        x, bw, bh = pad + i * step, step * .8, max(2, tall * n / ranked[0])
        hot = n >= ranked[2]
        body += f'<rect class="w" style="animation-delay:{i * 50}ms" x="{x:.1f}" y="{base - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{LIME if hot else CLAY}"/>'
        mid = round(x + bw / 2, 1)
        body += text(mid, round(base - bh - 8, 1), str(n), 13 if narrow else 16, "c b" + (" l" if hot else ""))
        name = dt.date.fromisoformat(m + "-01").strftime("%b")
        body += text(mid, base + 22, name[0] if narrow else name, 14 if narrow else 16, "c m")
    body += text(pad, h - 14, f"Top three months in lime. Updated {dt.date.fromisoformat(a['updated']).strftime('%-d %B %Y')}.", 14, "m")
    return svg(w, h, f"{total:,} GitHub contributions in the last year. Current streak {plural(a['streak'])}, longest {plural(a['longest'])}. By month: " + ", ".join(f"{m} {n}" for m, n in months), body, css)


BRAND = {
    "typescript": "#4a9be8", "javascript": "#f7df1e", "php": "#9aa3dc", "python": "#5b9fd6", "vuedotjs": "#4fc08d", "css3": "#4a9be8",
    "gnubash": "#6fce5c", "html5": "#f0693f", "dart": "#4fb8e8", "react": "#61dafb", "nuxtdotjs": "#00dc82", "tailwindcss": "#38bdf8", "electron": "#7fd3e6", "laravel": "#ff5a4c",
    "fastapi": "#1fb8a3", "nodedotjs": "#6cbf5a", "wordpress": "#55a8d4", "anthropic": "#e08a68", "googlegemini": "#9a9bf5", "langchain": "#5fc3b4",
    "modal": "#7fee64", "postgresql": "#7ba6dc", "mysql": "#6aa5c9", "redis": "#ff5a4c", "mongodb": "#58b85a", "sqlite": "#5fb4e0",
    "docker": "#3fa2f5", "amazonwebservices": "#ff9900", "linux": "#fcc624", "cloudflare": "#f6923a", "githubactions": "#5aa2ff",
    "linkedin": "#5aa9f0", "instagram": "#ff5f8a", "gmail": "#f0685c",
}


def icon(name, x, y, scale=.92):
    paths = json.loads((SRC / "icons.json").read_text())
    return f'<path transform="translate({x:.0f} {y:.0f}) scale({scale})" fill="{BRAND.get(name, WHITE)}" d="{paths[name]}"/>'


def languages(narrow):
    d = json.loads((DATA / "languages.json").read_text())
    css = """@keyframes out{from{transform:scaleX(0)}to{transform:none}}
.w{transform-box:fill-box;transform-origin:left;animation:out .8s cubic-bezier(.16,1,.3,1) both}"""
    w, pad, row = (400, 22, 38) if narrow else (1000, 44, 38)
    y0 = 148 if narrow else 124
    h = y0 + row * len(d["share"]) + (14 if narrow else 20)
    title = "WHAT I WRITE MOST"
    body = text(pad, 62 if narrow else 72, title, 46 if narrow else 56, "d")
    if narrow:
        body += text(pad, 88, f'{d["commits"]:,} code commits,', 15, "m") + text(pad, 108, d["period"], 15, "m")
    else:
        body += text(w - pad, 52, f'{d["commits"]:,} code commits', 16, "m e") + text(w - pad, 74, d["period"], 16, "m e")
    lx = 124 if narrow else 168
    full = w - 2 * pad - lx - (58 if narrow else 70)
    top = d["share"][0][1]
    for i, (n, v, ic) in enumerate(d["share"]):
        y, bw = y0 + i * row, full * v / top
        body += icon(ic, pad, y - 1) + text(pad + 34, y + 16, n, 16 if narrow else 18, "b")
        body += f'<rect class="w" style="animation-delay:{i * 60}ms" x="{pad + lx}" y="{y}" width="{bw:.1f}" height="20" rx="2" fill="{LIME if i == 0 else CLAY}"/>'
        body += text(round(pad + lx + bw + 10, 1), y + 16, f"{v:.1f}%", 16)
    return svg(w, h, "Language share of my commits: " + ", ".join(f"{n} {v}%" for n, v, _ in d["share"]), body, css)


STACK = [
    ("Interfaces", [("react", "React"), ("nextdotjs", "Next.js"), ("vuedotjs", "Vue"), ("nuxtdotjs", "Nuxt"), ("tailwindcss", "Tailwind CSS")]),
    ("Desktop, mobile", [("electron", "Electron"), ("react", "React Native"), ("expo", "Expo")]),
    ("Backend", [("laravel", "Laravel"), ("fastapi", "FastAPI"), ("nodedotjs", "Node.js"), ("express", "Express"), ("wordpress", "WordPress")]),
    ("AI", [("anthropic", "Claude"), ("openai", "OpenAI"), ("googlegemini", "Gemini"), ("langchain", "LangGraph"), ("modal", "Modal")]),
    ("Data", [("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("redis", "Redis"), ("mongodb", "MongoDB"), ("sqlite", "SQLite")]),
    ("Cloud", [("docker", "Docker"), ("amazonwebservices", "AWS"), ("linux", "Linux"), ("cloudflare", "Cloudflare"), ("githubactions", "GitHub Actions")]),
]


def stack(narrow):
    w, pad, cols = (400, 22, 2) if narrow else (1000, 44, 5)
    x0 = pad if narrow else 210
    cw = (w - pad - x0) / cols
    y = 108 if narrow else 122
    body = text(pad, 62 if narrow else 72, "WHAT I BUILD WITH", 50 if narrow else 56, "d")
    for label, items in STACK:
        if narrow:
            body += text(pad, y + 4, label, 16, "b l")
            y += 34
        else:
            body += text(pad, y + 6, label, 18, "b l")
        for i, (ic, name) in enumerate(items):
            x, yy = x0 + i % cols * cw, y + i // cols * 36
            body += icon(ic, x, yy - 11) + text(round(x + 32), yy + 6, name, 17)
        y += ((len(items) - 1) // cols + 1) * 36 + (18 if narrow else 14)
    return svg(w, y + (2 if narrow else 4), "Stack. " + ". ".join(f"{l}: " + ", ".join(n for _, n in i) for l, i in STACK), body)


def social(name, label):
    """A link button for the README."""
    w = 60 + round(len(label) * 10.2)
    return svg(w, 48, label, icon(name, 16, 13) + text(48, 30, label, 18, "b"))


def refresh():
    def ask(query):
        req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                     {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme"})
        r = json.load(urllib.request.urlopen(req, timeout=30))
        if r.get("errors"):
            sys.exit(f"GitHub API error: {r['errors']}")
        return r["data"]["user"]

    today = dt.datetime.now(dt.timezone.utc).date()
    cal = "contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}"
    years = " ".join(f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{{cal}}}' for y in range(FIRST_YEAR, today.year + 1))
    u = ask(f'{{user(login:"{LOGIN}"){{now:contributionsCollection{{{cal}}} {years}}}}}')
    days = {}
    for part in u.values():
        for week in part["contributionCalendar"]["weeks"]:
            days.update({d["date"]: d["contributionCount"] for d in week["contributionDays"] if d["date"] <= today.isoformat()})
    order = sorted(days)
    longest = run = 0
    for d in order:
        run = run + 1 if days[d] else 0
        longest = max(longest, run)
    # A day that is still in progress does not break the streak.
    done = order if days[order[-1]] else order[:-1]
    streak = next((i for i, d in enumerate(reversed(done)) if not days[d]), len(done))
    year_ago = (today - dt.timedelta(days=365)).isoformat()
    weekdays = [0] * 7
    for d in order:
        if d > year_ago:
            weekdays[dt.date.fromisoformat(d).weekday()] += days[d]
    months = {}
    for d in order:
        months[d[:7]] = months.get(d[:7], 0) + days[d]
    best = max(order, key=days.get)
    new = {
        "total": u["now"]["contributionCalendar"]["totalContributions"],
        "streak": streak,
        "longest": longest,
        "best_day": [best, days[best]],
        "weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][weekdays.index(max(weekdays))],
        "months": [list(m) for m in sorted(months.items())[-12:]],
    }
    path = DATA / "activity.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if any(old.get(k) != v for k, v in new.items()):
        path.write_text(json.dumps({"updated": today.isoformat(), **new}, indent=1) + "\n")


if __name__ == "__main__":
    if "--refresh" in sys.argv:
        refresh()
    for name, fn in (("hero", hero), ("activity", activity), ("languages", languages), ("stack", stack)):
        (OUT / f"{name}.svg").write_text(fn(False))
        (OUT / f"{name}-narrow.svg").write_text(fn(True))
    for name, label in (("googlechrome", "Portfolio"), ("gmail", "Email"), ("linkedin", "LinkedIn"), ("instagram", "Instagram")):
        (OUT / f"link-{label.lower()}.svg").write_text(social(name, label))
