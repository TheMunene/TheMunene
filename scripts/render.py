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
import zoneinfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, OUT, DATA = ROOT / "assets/src", ROOT / "assets", ROOT / "data"
LOGIN, FIRST_YEAR = "TheMunene", 2023
ZONE = "Africa/Nairobi"  # decides which day a contribution belongs to

BASE, SOFT, WHITE, MUTE = "#061a1c", "#17393a", "#f1fbf6", "#9dbab5"
MINT, FLAME, YELLOW, SKY = "#3df5b0", "#ff7a2f", "#ffd23f", "#5ccfff"
# Character widths of the display font, in ems
WIDTHS = {"a": 0.575, "b": 0.6, "c": 0.558, "d": 0.602, "e": 0.583, "f": 0.4, "g": 0.602, "h": 0.594, "i": 0.272, "j": 0.287, "k": 0.567, "l": 0.262, "m": 0.861, "n": 0.592, "o": 0.592, "p": 0.602, "q": 0.595, "r": 0.409, "s": 0.536, "t": 0.414, "u": 0.591, "v": 0.51, "w": 0.729, "x": 0.528, "y": 0.593, "z": 0.498, "A": 0.646, "B": 0.67, "C": 0.655, "D": 0.688, "E": 0.606, "F": 0.576, "G": 0.676, "H": 0.698, "I": 0.276, "J": 0.58, "K": 0.651, "L": 0.561, "M": 0.801, "N": 0.697, "O": 0.7, "P": 0.646, "Q": 0.7, "R": 0.675, "S": 0.637, "T": 0.584, "U": 0.7, "V": 0.65, "W": 0.879, "X": 0.652, "Y": 0.634, "Z": 0.592, "0": 0.652, "1": 0.382, "2": 0.574, "3": 0.603, "4": 0.579, "5": 0.606, "6": 0.622, "7": 0.522, "8": 0.638, "9": 0.627, " ": 0.272, ",": 0.238, ".": 0.238}
DIGIT = max(WIDTHS[c] for c in "0123456789")


def b64(name):
    return base64.b64encode((SRC / name).read_bytes()).decode()


def width(s, size):
    return sum(WIDTHS.get(c, .6) for c in s) * size


def svg(w, h, title, body, css="", cut=22, fonts=""):
    """A panel with two cut corners over a faint dot grid."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">
<title>{title}</title>
<style>
@font-face{{font-family:D;src:url(data:font/woff2;base64,{b64("display.woff2")})}}
@font-face{{font-family:T;src:url(data:font/woff2;base64,{b64("text.woff2")})}}{fonts}
text{{font-family:T,"Segoe UI","Helvetica Neue",Arial,sans-serif;fill:{WHITE}}}
.d{{font-family:D,"Segoe UI","Arial Black",sans-serif}}
.m{{fill:{MUTE}}}.a{{fill:{MINT}}}.e{{text-anchor:end}}.c{{text-anchor:middle}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs><clipPath id="frame"><path d="M0 0H{w - cut}L{w} {cut}V{h}H{cut}L0 {h - cut}z"/></clipPath>
<pattern id="dots" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="10" cy="10" r="1" fill="{SOFT}"/></pattern></defs>
<g clip-path="url(#frame)"><path fill="{BASE}" d="M0 0H{w}V{h}H0z"/><path fill="url(#dots)" d="M0 0H{w}V{h}H0z"/>
{body}
</g></svg>
"""


def text(x, y, s, size, cls="", extra=""):
    s = s.replace("&", "&amp;")
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" class="{cls}" {extra}>{s}</text>'


def plural(n):
    return f"{n} day" + ("" if n == 1 else "s")


def nice(date, form="%-d %B %Y"):
    return dt.date.fromisoformat(date).strftime(form)


# What the banner says I build, typed out in turn.
WORDS = ["systems", "websites", "mobile apps", "desktop apps", "AI agents", "APIs"]
TYPE = 3.2  # seconds per word

SHAPES = [
    ("ai", "AI", MINT), ("openai", "ChatGPT", WHITE), ("claude", "Claude", "#e08a68"), ("typescript", "TypeScript", "#4a9be8"),
    ("javascript", "JavaScript", "#f7df1e"), ("python", "Python", "#5b9fd6"), ("php", "PHP", "#9aa3dc"), ("react", "React", "#61dafb"),
    ("nextdotjs", "Next.js", WHITE), ("vuedotjs", "Vue", "#4fc08d"), ("nuxtdotjs", "Nuxt", "#00dc82"), ("laravel", "Laravel", "#ff5a4c"),
    ("nodedotjs", "Node.js", "#6cbf5a"), ("electron", "Electron", "#7fd3e6"), ("html5", "HTML", "#f0693f"), ("css3", "CSS", "#4a9be8"),
    ("database", "SQL", WHITE), ("docker", "Docker", "#3fa2f5"), ("bug", "1 free bug", FLAME),
]
HOLD = 2.6  # seconds per picture


def digits(x0, y0, cols, rows, cw, ch, left, top, caption, fade):
    """A field of characters with light falling through it. Cells light up to draw each of
    SHAPES in turn. left and top place the pictures, in cells. fade is a gradient vector."""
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
    box = f'x="{x0}" y="{y0}" width="{cols * cw:g}" height="{rows * ch:g}"'
    drops = "".join(
        f'<rect class="rain" x="{x0 + i * cw:g}" y="{y0 - 150}" width="{cw}" height="150" fill="url(#fall)" '
        f'style="animation-duration:{rnd.uniform(3, 7):.1f}s;animation-delay:-{rnd.uniform(0, 7):.1f}s"/>' for i in range(cols))
    body = (f'<linearGradient id="fall" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<linearGradient id="fade" gradientUnits="userSpaceOnUse" {fade}><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="rain" maskUnits="userSpaceOnUse" {box}>{drops}</mask><mask id="edge" maskUnits="userSpaceOnUse" {box}><rect {box} fill="url(#fade)"/></mask>'
            f'<g mask="url(#edge)"><g class="g" style="--c:#24504e">{glyphs(every)}</g><g class="g" style="--c:#2bb58a" mask="url(#rain)">{glyphs(every)}</g></g>')
    for n, (name, label, colour) in enumerate(SHAPES):
        cells = [(left + i, top + j) for j, row in enumerate(art[name]) for i, c in enumerate(row) if c == "#"]
        rnd.shuffle(cells)
        for k in range(5):
            part = set(cells[k::5])
            tiles = "".join(f"M{x0 + i * cw:.4g} {y0 + j * ch:.4g}h{cw - .7:.3g}v{ch - .7:.3g}h-{cw - .7:.3g}z" for i, j in sorted(part))
            body += f'<g class="g shape s{n}" style="--c:{BASE};animation-delay:{n * HOLD + k * .07:.2f}s"><path fill="{colour}" d="{tiles}"/>{glyphs(part)}</g>'
        x, y, size = caption
        body += (f'<text class="d e shape s{n}" x="{x}" y="{y}" font-size="{size}" '
                 f'style="animation-delay:{n * HOLD + .15:.2f}s;fill:{colour};stroke:{BASE};stroke-width:10;stroke-linejoin:round;paint-order:stroke">{label}</text>')
    return body


def typed(x, y, size):
    """WORDS typed one after another, with a cursor that follows the last letter."""
    out = ""
    for n, word in enumerate(WORDS):
        w = width(word, size) + size * .06
        when = f"animation-delay:{n * TYPE:g}s;--w:{w:.0f}px;--n:steps({len(word)})"
        out += (f'<clipPath id="w{n}"><rect class="reveal" style="{when}" x="{x}" y="{y - size}" width="{w:.0f}" height="{size * 1.4:.0f}"/></clipPath>'
                f'<g class="word k{n}" style="animation-delay:{n * TYPE:g}s"><g clip-path="url(#w{n})">{text(x, y, word, size, "d a")}</g>'
                f'<g class="cursor" style="{when}"><rect class="blink" x="{x + size * .04:.0f}" y="{y - size * .74:.0f}" width="{size * .42:.0f}" height="{size * .8:.0f}" fill="{FLAME}"/></g></g>')
    return out


def hero(narrow):
    loop, talk = HOLD * len(SHAPES), TYPE * len(WORDS)
    at = lambda sec, total: f"{100 * sec / total:.2f}%"
    css = f"""@keyframes shape{{0%{{opacity:0}}{at(.25, loop)},{at(HOLD - .2, loop)}{{opacity:1}}{at(HOLD + .05, loop)},100%{{opacity:0}}}}
.shape{{opacity:0;animation:shape {loop:g}s linear infinite}}
.g text{{font-family:M,monospace;font-size:{9 if narrow else 11}px;fill:var(--c);text-anchor:middle}}
@keyframes word{{0%,{at(TYPE - .02, talk)}{{opacity:1}}{at(TYPE, talk)},100%{{opacity:0}}}}
.word{{opacity:0;animation:word {talk:g}s linear infinite}}
@keyframes reveal{{0%{{transform:scaleX(0);animation-timing-function:var(--n)}}{at(.8, talk)},{at(TYPE - .4, talk)}{{transform:scaleX(1);animation-timing-function:var(--n)}}{at(TYPE - .05, talk)},100%{{transform:scaleX(0)}}}}
.reveal{{transform-box:fill-box;transform-origin:left;animation:reveal {talk:g}s infinite both}}
@keyframes cursor{{0%{{transform:translateX(0);animation-timing-function:var(--n)}}{at(.8, talk)},{at(TYPE - .4, talk)}{{transform:translateX(var(--w));animation-timing-function:var(--n)}}{at(TYPE - .05, talk)},100%{{transform:translateX(0)}}}}
.cursor{{transform:translateX(var(--w));animation:cursor {talk:g}s infinite both}}
@keyframes blink{{50%{{opacity:0}}}}.blink{{animation:blink .9s steps(1) infinite}}
@keyframes rain{{to{{transform:translateY(620px)}}}}.rain{{animation:rain 5s linear infinite}}
@media (prefers-reduced-motion:reduce){{.s0,.k0{{opacity:1}}}}"""
    if narrow:
        w, h = 400, 548
        body = (digits(0, 0, 48, 31, 8.4, 10, 10, 3, (380, 292, 30), 'x1="0" y1="310" x2="0" y2="200"')
                + text(20, 358, "I build", 50, "d") + typed(20, 412, 50) + text(20, 456, "for a living.", 30, "d")
                + text(20, 506, "The bugs are complimentary 🐛", 21, "", f'style="fill:{FLAME}"'))
    else:
        w, h = 1000, 400
        body = (digits(430, 0, 57, 34, 10, 12, 27, 3, (968, 362, 36), 'x1="430" y1="0" x2="660" y2="0"')
                + text(44, 112, "I build", 82, "d") + typed(44, 200, 82) + text(44, 272, "for a living.", 48, "d")
                + text(44, 336, "The bugs are complimentary 🐛", 25, "", f'style="fill:{FLAME}"'))
    mono = f'\n@font-face{{font-family:M;src:url(data:font/woff2;base64,{b64("mono.woff2")})}}'
    return svg(w, h, "I build systems, websites, mobile apps, desktop apps, AI agents and APIs for a living. The bugs are complimentary.", body, css, fonts=mono)


ROLL = """@keyframes roll{0%{transform:translateY(0);animation-timing-function:cubic-bezier(.2,.8,.2,1)}8%,100%{transform:translateY(var(--roll))}}
.reel{animation:roll 20s infinite both}
@keyframes up{0%{transform:scaleY(0);animation-timing-function:cubic-bezier(.16,1,.3,1)}5%,98%{transform:none}100%{transform:scaleY(0)}}
.up{transform-box:fill-box;transform-origin:bottom;animation:up 20s infinite both}
@keyframes out{0%{transform:scaleX(0);animation-timing-function:cubic-bezier(.16,1,.3,1)}6%,98%{transform:none}100%{transform:scaleX(0)}}
.out{transform-box:fill-box;transform-origin:left;animation:out 20s infinite both}"""


def counter(x, y, n, size, colour=MINT):
    """A number as an odometer: each digit rolls to its value, rests, then counts again."""
    out, top, look = "", y - size * .84, f'style="fill:{colour}"'
    for i, c in enumerate(f"{n:,}"):
        if c == ",":
            out += text(round(x, 1), y, c, size, "d", look)
            x += size * WIDTHS[","]
            continue
        reel = "".join(text(round(x + size * DIGIT / 2, 1), round(y - k * size, 1), str((int(c) - k) % 10), size, "d c", look) for k in range(11))
        out += (f'<svg x="0" y="{top:.1f}" width="1000" height="{size * .94:.1f}" viewBox="0 {top:.1f} 1000 {size * .94:.1f}">'
                f'<g class="reel" style="--roll:{size * 10}px;animation-delay:{i * .12:.2f}s">{reel}</g></svg>')
        x += size * DIGIT
    return out


def rungs(x, y, w, h, step=9):
    """Dark lines that split tall bars into LED segments."""
    return f'<path stroke="{BASE}" stroke-width="2.5" d="' + "".join(f"M{x:g} {y + h - k * step:g}h{w:g}" for k in range(1, int(h / step) + 1)) + '"/>'


def slits(x, y, w, h, step=11):
    """Dark lines that split long bars into LED segments."""
    return f'<path stroke="{BASE}" stroke-width="2.5" d="' + "".join(f"M{x + k * step:g} {y:g}v{h:g}" for k in range(1, int(w / step) + 1)) + '"/>'


def activity(narrow):
    a = json.loads((DATA / "activity.json").read_text())
    months, total = a["months"], a["total"]
    w, h, pad = (400, 452, 20) if narrow else (1000, 400, 44)
    size = 64 if narrow else 76
    body = counter(pad, 78 if narrow else 98, total, size)
    if narrow:
        body += text(pad, 108, "contributions in the last year", 18)
    else:
        body += text(pad + width(f"{total:,}", size) + 34, 74, "contributions", 24) + text(pad + width(f"{total:,}", size) + 34, 100, "in the last year", 18, "m")
    base, tall = (390, 216) if narrow else (340, 186)
    step, most = (w - 2 * pad) / len(months), max(n for _, n in months)
    ranked = sorted((n for _, n in months), reverse=True)
    bars = labels = ""
    for i, (m, n) in enumerate(months):
        x, bw, bh = pad + i * step, step * .78, max(4, tall * n / most)
        hot = n >= ranked[2]
        bars += f'<rect class="up" style="animation-delay:{i * 60}ms" x="{x:.1f}" y="{base - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{FLAME if hot else MINT}"/>'
        mid, name = round(x + bw / 2, 1), nice(m + "-01", "%b")
        labels += text(mid, round(base - bh - 9, 1), str(n), 13 if narrow else 17, "d c", f'style="fill:{FLAME}"' if hot else "")
        labels += text(mid, base + 22, name[0] if narrow else name, 15 if narrow else 17, "c m")
    body += bars + rungs(pad, base - tall, w - 2 * pad, tall) + labels
    body += text(pad, h - 14, f"My three busiest months are in orange. Updated {nice(a['updated'])}." if not narrow else f"Busiest months in orange. Updated {nice(a['updated'], '%-d %b %Y')}.", 15, "m")
    return svg(w, h, f"{total:,} GitHub contributions in the last year. By month: " + ", ".join(f"{nice(m + '-01', '%b')} {n}" for m, n in months), body, ROLL)


PICTO = {
    "trophy": (YELLOW, "M7 3h10v2h4v3a5 5 0 0 1-4.600 5A5.500 5.500 0 0 1 13 15.900V18h4v3H7v-3h4v-2.100A5.500 5.500 0 0 1 7.600 13 5 5 0 0 1 3 8V5h4zM5 7v1a3 3 0 0 0 2 2.800V7zm14 0h-2v3.800A3 3 0 0 0 19 8z"),
    "bolt": (SKY, "M14 1 4 14h6l-1 9 11-14h-7z"),
    "calendar": (MINT, "M7 2v2H3v18h18V4h-4V2h-3v2h-4V2zM6 10h12v9H6zM8 12v2h2v-2zM13 15v2h2v-2z"),
}


def flame(x, y, scale, lit):
    outer, inner = (FLAME, YELLOW) if lit else (SOFT, MUTE)
    return (f'<g transform="translate({x} {y}) scale({scale})"><path class="burn" fill="{outer}" d="M12 1c1 4-1.500 5.500-3.500 8C6.800 11 5 13 5 16a7 7 0 0 0 14 0c0-3-1.500-5-3-7-.5 1.500-1 2.300-2 3C14.500 8 14 4 12 1z"/>'
            f'<path class="burn fast" fill="{inner}" d="M12 12c.5 2-2.800 3.200-2.800 6.200a2.800 2.800 0 0 0 5.600 0c0-2.200-1.300-3.700-2.800-6.200z"/></g>')


def streak(narrow):
    a = json.loads((DATA / "activity.json").read_text())
    css = """@keyframes burn{0%,100%{transform:scale(1) skewX(0)}25%{transform:scale(1.04,.95) skewX(2.5deg)}50%{transform:scale(.96,1.07) skewX(-2deg)}75%{transform:scale(1.03,.98) skewX(-3deg)}}
.burn{transform-box:fill-box;transform-origin:50% 100%;animation:burn 1.3s ease-in-out infinite}.fast{animation-duration:.8s}
@keyframes glint{0%,12%,100%{transform:none}4%{transform:rotate(-9deg) scale(1.12)}8%{transform:rotate(7deg) scale(1.12)}}
.glint{transform-box:fill-box;transform-origin:center;animation:glint 5s ease-in-out infinite}
@keyframes scan{0%,9%,100%{opacity:1}4%{opacity:.25}}.cell{animation:scan 4s linear infinite}"""
    w, h, pad = (400, 530, 20) if narrow else (1000, 330, 44)
    n = a["streak"]
    if narrow:
        body = flame(4, 12, 4.6, n) + text(122, 82, plural(n), 56, "d", f'style="fill:{FLAME}"') + text(124, 110, "current streak", 19)
        rows, big = [(pad, 152), (pad, 214), (pad, 276)], 32
    else:
        body = flame(26, 28, 7, n) + text(200, 122, plural(n), 92, "d", f'style="fill:{FLAME}"') + text(204, 160, "current streak", 24)
        rows, big = [(600, 44), (600, 104), (600, 164)], 34
    facts = [("trophy", plural(a["longest"]), "longest streak"), ("bolt", f'{a["best_day"][1]} in a day', f'record, {nice(a["best_day"][0], "%-d %b %Y")}'), ("calendar", a["weekday"], "busiest weekday")]
    for i, ((x, y), (pic, value, label)) in enumerate(zip(rows, facts)):
        colour, path = PICTO[pic]
        body += (f'<g transform="translate({x} {y}) scale(1.8)"><path class="glint" style="animation-delay:{i * .6}s" fill-rule="evenodd" fill="{colour}" d="{path}"/></g>'
                 + text(x + 60, y + 24, value, big, "d") + text(x + 60, y + 45, label, 16, "m"))
    days, cols = a["last_days"], 10 if narrow else 30
    step = (w - 2 * pad) / cols
    y0, side = (358, step - 6) if narrow else (246, step - 5)
    top = max(1, max(c for _, c in days))
    for i, (_, c) in enumerate(days):
        x, y = pad + i % cols * step, y0 + i // cols * (side + 6)
        shade = SOFT if not c else MINT if c > top * .4 else "#22b586" if c > top * .12 else "#1a7f63"
        body += f'<rect class="cell" style="animation-delay:{i * 70}ms" x="{x:.1f}" y="{y:.1f}" width="{side:.1f}" height="{side:.1f}" fill="{shade}"/>'
    body += text(pad, h - 18, "My last 30 days. Brighter means busier.", 15, "m")
    return svg(w, h, f"Current streak {plural(n)}. Longest streak {plural(a['longest'])}. Record {a['best_day'][1]} contributions on {nice(a['best_day'][0])}. Busiest weekday {a['weekday']}.", body, css)


def total(narrow):
    a = json.loads((DATA / "activity.json").read_text())
    years = a["years"]
    row = 36
    w, pad = (400, 20) if narrow else (1000, 44)
    body = text(pad, 46 if narrow else 62, "All-time contributions", 28 if narrow else 30, "d")
    size = 96 if narrow else 128
    body += counter(pad, 140 if narrow else 180, a["all_time"], size)
    note = f"on {a['active_days']} different days since {FIRST_YEAR}"
    body += text(pad, 174 if narrow else 222, note, 18 if narrow else 20, "m")
    x, y0, full = (pad + 58, 206, 236) if narrow else (600, 44, 270)
    most = max(years.values())
    h = y0 + row * len(years) + 14 if narrow else max(254, y0 + row * len(years) + 24)
    for i, (year, n) in enumerate(years.items()):
        y, bw = y0 + i * row, max(8, full * n / most)
        body += text(x - 58, y + 18, year, 18, "m")
        body += f'<rect class="out" style="animation-delay:{i * 90}ms" x="{x}" y="{y}" width="{bw:.1f}" height="22" fill="{FLAME if n == most else MINT}"/>' + slits(x, y, bw, 22)
        body += text(round(x + bw + 10, 1), y + 18, f"{n:,}", 18, "d")
    return svg(w, h, f"{a['all_time']:,} contributions in total since {FIRST_YEAR}. " + ", ".join(f"{y}: {n:,}" for y, n in years.items()), body, ROLL)


BRAND = {
    "typescript": "#4a9be8", "javascript": "#f7df1e", "php": "#9aa3dc", "python": "#5b9fd6", "vuedotjs": "#4fc08d", "css3": "#4a9be8",
    "gnubash": "#6fce5c", "html5": "#f0693f", "dart": "#4fb8e8", "react": "#61dafb", "nuxtdotjs": "#00dc82", "tailwindcss": "#38bdf8", "electron": "#7fd3e6", "laravel": "#ff5a4c",
    "fastapi": "#1fb8a3", "nodedotjs": "#6cbf5a", "wordpress": "#55a8d4", "anthropic": "#e08a68", "googlegemini": "#9a9bf5", "langchain": "#5fc3b4",
    "modal": "#7fee64", "postgresql": "#7ba6dc", "mysql": "#6aa5c9", "redis": "#ff5a4c", "mongodb": "#58b85a", "sqlite": "#5fb4e0",
    "docker": "#3fa2f5", "amazonwebservices": "#ff9900", "linux": "#fcc624", "cloudflare": "#f6923a", "githubactions": "#5aa2ff",
    "linkedin": "#5aa9f0", "gmail": "#f0685c",
}


def icon(name, x, y, scale=.92):
    paths = json.loads((SRC / "icons.json").read_text())
    return f'<path transform="translate({x:.0f} {y:.0f}) scale({scale})" fill="{BRAND.get(name, WHITE)}" d="{paths[name]}"/>'


def languages(narrow):
    d = json.loads((DATA / "languages.json").read_text())
    w, pad, row = (400, 20, 38) if narrow else (1000, 44, 38)
    y0 = 116 if narrow else 100
    h = y0 + row * len(d["share"]) + 14
    body = text(pad, 46 if narrow else 62, "What I write most", 30 if narrow else 36, "d")
    note = f'{d["commits"]:,} commits, {d["period"]}'
    body += text(pad, 74, note, 15, "m") if narrow else text(w - pad, 58, note, 17, "m e")
    lx = 130 if narrow else 168
    full = w - 2 * pad - lx - (62 if narrow else 76)
    most = d["share"][0][1]
    for i, (name, v, ic) in enumerate(d["share"]):
        y, bw = y0 + i * row, max(4, full * v / most)
        body += icon(ic, pad, y - 1) + text(pad + 34, y + 17, name, 18 if narrow else 20)
        body += f'<rect class="out" style="animation-delay:{i * 80}ms" x="{pad + lx}" y="{y}" width="{bw:.1f}" height="21" fill="{BRAND.get(ic, MINT)}"/>' + slits(pad + lx, y, bw, 21)
        body += text(round(pad + lx + bw + 10, 1), y + 17, f"{v:.1f}%", 18, "d")
    return svg(w, h, "Language share of my commits: " + ", ".join(f"{n} {v}%" for n, v, _ in d["share"]), body, ROLL)


STACK = [
    ("Interfaces", [("react", "React"), ("nextdotjs", "Next.js"), ("vuedotjs", "Vue"), ("nuxtdotjs", "Nuxt"), ("tailwindcss", "Tailwind CSS")]),
    ("Desktop, mobile", [("electron", "Electron"), ("react", "React Native"), ("expo", "Expo")]),
    ("Backend", [("laravel", "Laravel"), ("fastapi", "FastAPI"), ("nodedotjs", "Node.js"), ("express", "Express"), ("wordpress", "WordPress")]),
    ("AI", [("anthropic", "Claude"), ("openai", "OpenAI"), ("googlegemini", "Gemini"), ("langchain", "LangGraph"), ("modal", "Modal")]),
    ("Data", [("postgresql", "PostgreSQL"), ("mysql", "MySQL"), ("redis", "Redis"), ("mongodb", "MongoDB"), ("sqlite", "SQLite")]),
    ("Cloud", [("docker", "Docker"), ("amazonwebservices", "AWS"), ("linux", "Linux"), ("cloudflare", "Cloudflare"), ("githubactions", "GitHub Actions")]),
]


def stack(narrow):
    css = """@keyframes hop{0%,6%,100%{transform:none}3%{transform:translateY(-5px)}}.hop{animation:hop 9s ease-in-out infinite}"""
    w, pad, cols = (400, 20, 2) if narrow else (1000, 44, 5)
    x0 = pad if narrow else 214
    cw = (w - pad - x0) / cols
    y, order = (90 if narrow else 112), 0
    body = text(pad, 46 if narrow else 62, "What I build with", 30 if narrow else 36, "d")
    for label, items in STACK:
        body += text(pad, y + 6, label, 19, "d a")
        y += 34 if narrow else 0
        for i, (ic, name) in enumerate(items):
            x, yy = x0 + i % cols * cw, y + i // cols * 36
            body += f'<g class="hop" style="animation-delay:{order * .3:.1f}s">{icon(ic, x, yy - 11)}</g>' + text(round(x + 31), yy + 6, name, 18)
            order += 1
        y += ((len(items) - 1) // cols + 1) * 36 + (16 if narrow else 14)
    return svg(w, y - (4 if narrow else 12), "Stack. " + ". ".join(f"{l}: " + ", ".join(n for _, n in i) for l, i in STACK), body, css)


def link(name, label):
    """A link button for the README."""
    w = 64 + round(width(label, 19))
    return svg(w, 48, label, icon(name, 16, 13) + text(48, 31, label, 19, "d"), cut=10)


def refresh():
    def ask(query):
        req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                     {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme", "Time-Zone": ZONE})
        r = json.load(urllib.request.urlopen(req, timeout=30))
        if r.get("errors"):
            sys.exit(f"GitHub API error: {r['errors']}")
        return r["data"]["user"]

    today = dt.datetime.now(zoneinfo.ZoneInfo(ZONE)).date()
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
        "all_time": sum(days.values()),
        "active_days": sum(1 for n in days.values() if n),
        "years": {str(y): sum(n for d, n in days.items() if d[:4] == str(y)) for y in range(FIRST_YEAR, today.year + 1)},
        "last_days": [[d, days[d]] for d in order[-30:]],
        "months": [list(m) for m in sorted(months.items())[-12:]],
    }
    path = DATA / "activity.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if any(old.get(k) != v for k, v in new.items()):
        path.write_text(json.dumps({"updated": today.isoformat(), **new}, indent=1) + "\n")


if __name__ == "__main__":
    if "--refresh" in sys.argv:
        refresh()
    for name, fn in (("hero", hero), ("activity", activity), ("streak", streak), ("total", total), ("languages", languages), ("stack", stack)):
        (OUT / f"{name}.svg").write_text(fn(False))
        (OUT / f"{name}-narrow.svg").write_text(fn(True))
    for name, label in (("googlechrome", "Portfolio"), ("gmail", "Email"), ("linkedin", "LinkedIn")):
        (OUT / f"link-{label.lower()}.svg").write_text(link(name, label))
