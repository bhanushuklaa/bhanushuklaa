"""Generate every animated SVG used by the profile README.

Runs in GitHub Actions with the built-in GITHUB_TOKEN, so there is no server
to host and no personal token to expire. Nothing is written unless the GitHub
request succeeds, so a failed run leaves the previous cards in place.
"""
from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text(encoding="utf-8"))

BG, PANEL, LINE = "#0D1117", "#161B22", "#30363D"
INK, MUTED = "#E6EDF3", "#9DA7B3"
ACCENT = "#58A6FF"
CYAN, VIOLET, PINK, GREEN, AMBER = "#39C5CF", "#A78BFA", "#F778BA", "#3FB950", "#E3A03C"
# Categorical order for the language chart (checked for colour-blind separation).
SERIES = ["#3987E5", "#D95926", "#199E70", "#C98500", "#D55181"]
OTHER = "#6E7681"
SANS = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"


# ---------------------------------------------------------------- GitHub data

def graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is not available.")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-cards",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub request failed: {exc.code} {details}") from exc
    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL errors: {result['errors']}")
    return result["data"]


def fetch(login: str) -> dict:
    user = graphql(
        """query($login: String!) { user(login: $login) {
          followers { totalCount }
          contributionsCollection { contributionYears }
          repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
            nodes { languages(first: 20) { edges { size node { name } } } }
          } } }""",
        {"login": login},
    )["user"]
    if not user:
        raise RuntimeError(f"GitHub user '{login}' was not found.")

    years = sorted(user["contributionsCollection"]["contributionYears"])
    fields = " ".join(
        f"""y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") {{
          contributionCalendar {{ totalContributions
            weeks {{ contributionDays {{ date contributionCount }} }} }} }}"""
        for y in years
    )
    by_year = graphql(
        f"query($login: String!) {{ user(login: $login) {{ {fields} }} }}", {"login": login}
    )["user"]

    languages: dict[str, int] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            languages[name] = languages.get(name, 0) + edge["size"]

    return {
        "followers": user["followers"]["totalCount"],
        "languages": languages,
        "years": {y: by_year[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years},
        "days": {
            day["date"]: day["contributionCount"]
            for c in by_year.values()
            for week in c["contributionCalendar"]["weeks"]
            for day in week["contributionDays"]
        },
    }


def streaks(days: dict[str, int], today: date) -> tuple[tuple, tuple]:
    """Return (length, first day, last day) for the current and longest streaks."""
    longest = run = (0, None, None)
    for key in sorted(k for k in days if k <= today.isoformat()):
        day = date.fromisoformat(key)
        if days[key]:
            run = (run[0] + 1, run[1] or day, day)
            if run[0] > longest[0]:
                longest = run
        elif day != today:  # a quiet today does not end the streak yet
            run = (0, None, None)
    return run, longest


# ---------------------------------------------------------------- SVG helpers

def svg(width: int, height: int, label: str, body: str, css: str = "", card: bool = True) -> str:
    frame = (
        f'<rect x=".5" y=".5" width="{width-1}" height="{height-1}" rx="10" fill="{BG}" stroke="{LINE}"/>'
        if card else ""
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">
<title>{escape(label)}</title>
<style>
text {{ font-family: {SANS}; fill: {INK} }}
.mono {{ font-family: {MONO} }}
.muted {{ fill: {MUTED} }}
.in {{ animation: in .6s ease-out both }}
@keyframes in {{ from {{ opacity: 0; transform: translateY(6px) }} to {{ opacity: 1; transform: none }} }}
{css}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important }} }}
</style>
{frame}
{body}
</svg>
"""


def text(x, y, value, size=14, cls="", anchor="start", weight=400, extra="") -> str:
    return (f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(str(value))}</text>')


def icon(name: str, x: float, y: float, size: float, color: str) -> str:
    return (f'<path transform="translate({x} {y}) scale({size/24:.4f})" fill="{color}" '
            f'd="{ICONS[name]}"/>')


def delay(seconds: float) -> str:
    return f'style="animation-delay:{seconds:.2f}s"'


# Dots that travel along a path, and a small line-drawn drone.
MOTION_CSS = """
.pk { offset-rotate: 0deg; animation: go 4s linear infinite }
@keyframes go { 0% { offset-distance: 0%; opacity: 0 } 12%, 88% { opacity: 1 } 100% { offset-distance: 100%; opacity: 0 } }
.rotor { transform-box: fill-box; transform-origin: center; animation: rotor .5s ease-in-out infinite alternate }
@keyframes rotor { from { transform: scaleX(1) } to { transform: scaleX(.45) } }
.node { animation: node 4s ease-in-out infinite } @keyframes node { 50% { opacity: .35 } }
"""


def packet(path: str, color: str, seconds: float, start: float, r: float = 3) -> str:
    return (f'<circle class="pk" r="{r}" fill="{color}" style="offset-path:path(\'{path}\');'
            f'animation-duration:{seconds}s;animation-delay:{start:.2f}s"/>')


def drone(color: str) -> str:
    """About 48 by 22 units, centred on the origin, with the camera underneath."""
    return (f'<g fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round">'
            '<path d="M-18 -5L-7 0M18 -5L7 0M-18 -5v-4M18 -5v-4"/><rect x="-8" y="-4" width="16" height="8" rx="3"/>'
            '<path class="rotor" d="M-26 -10h16"/><path class="rotor" d="M10 -10h16"/></g>'
            f'<circle cy="7" r="3" fill="{color}"/>')


# ---------------------------------------------------------------- Banner cards

def wave(y: int, amp: int, period: int, bottom: int) -> str:
    """A wave one period wider than the canvas, so sliding by a period loops."""
    path, x = f"M0 {y}", 0
    while x < 900 + period:
        path += f" q{period/4} {-amp} {period/2} 0 t{period/2} 0"
        x += period
    return f"{path} V{bottom} H0 Z"


WAVE_CSS = """
.w1 { animation: slide1 24s linear infinite } .w2 { animation: slide2 40s linear infinite }
@keyframes slide1 { to { transform: translateX(-450px) } }
@keyframes slide2 { to { transform: translateX(-900px) } }
"""


def waves(y: int, amp: int, bottom: int) -> str:
    return (f'<path class="w2" d="{wave(y, amp, 900, bottom)}" fill="{ACCENT}" opacity=".12"/>'
            f'<path class="w1" d="{wave(y + 14, amp * 2 // 3, 450, bottom)}" fill="{ACCENT}" opacity=".18"/>')


def network() -> str:
    """Linked nodes on both sides of the name, with data moving between them."""
    nodes = [(34, 40), (92, 84), (58, 138), (142, 34), (172, 112), (206, 62), (118, 158),
             (866, 44), (806, 80), (846, 134), (758, 36), (728, 108), (694, 64), (786, 160)]
    links = [(0, 1), (0, 3), (1, 2), (1, 3), (1, 4), (3, 5), (4, 5), (2, 6), (4, 6),
             (7, 8), (7, 10), (8, 9), (8, 10), (8, 11), (10, 12), (11, 12), (9, 13), (11, 13)]
    paths = [f"M{nodes[a][0]} {nodes[a][1]}L{nodes[b][0]} {nodes[b][1]}" for a, b in links]
    body = f'<path d="{"".join(paths)}" stroke="{ACCENT}" stroke-opacity=".22"/>'
    body += "".join(f'<circle class="node" cx="{x}" cy="{y}" r="{3 + i % 2}" fill="{[ACCENT, CYAN, VIOLET][i % 3]}" {delay(-i * .6)}/>'
                    for i, (x, y) in enumerate(nodes))
    return body + "".join(packet(path, INK, 3.5, -(i * 1.3) % 3.5 - 3.5, 2) for i, path in enumerate(paths) if i % 2 == 0)


def header() -> str:
    body = f"""<defs><clipPath id="round"><rect width="900" height="260" rx="10"/></clipPath>
<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" x2="900" y1="0" y2="0" spreadMethod="repeat">
<stop offset="0" stop-color="{INK}"/><stop offset=".35" stop-color="{INK}"/><stop offset=".5" stop-color="{ACCENT}"/><stop offset=".65" stop-color="{INK}"/><stop offset="1" stop-color="{INK}"/>
<animateTransform attributeName="gradientTransform" type="translate" from="0" to="900" dur="8s" repeatCount="indefinite"/></linearGradient>
<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".5"/><stop offset="1" stop-color="{CYAN}" stop-opacity=".04"/></linearGradient></defs>
<g clip-path="url(#round)"><rect width="900" height="260" fill="{BG}"/>{network()}
<g class="fly"><g class="bob"><path class="beam" d="M-3 10L-34 80H34L3 10Z" fill="url(#beam)"/>{drone(INK)}</g></g>
{waves(222, 24, 260)}</g>
<g class="in">{text(450, 92, "Bhanu Pratap Shukla", 48, anchor="middle", weight=700, extra='style="fill:url(#shine)"')}</g>
<rect class="rule" x="420" y="110" width="60" height="3" rx="1.5" fill="{ACCENT}"/>
<g class="in" {delay(.25)}>{text(450, 146, "Backend Developer  |  AI  |  Computer Vision  |  Spatial Computing", 19, "muted", "middle")}</g>"""
    css = MOTION_CSS + WAVE_CSS + """.rule { transform-origin: 450px 0; animation: rule 5s ease-in-out infinite alternate } @keyframes rule { from { transform: scaleX(.6) } to { transform: scaleX(2) } }
.fly { transform: translate(450px, 184px); animation: fly 24s -8s linear infinite } @keyframes fly { from { transform: translate(-60px, 184px) } to { transform: translate(960px, 184px) } }
.bob { animation: bob 3s ease-in-out infinite alternate } @keyframes bob { from { transform: translateY(-3px) } to { transform: translateY(4px) } }
.beam { animation: beam 2s ease-in-out infinite alternate } @keyframes beam { from { opacity: .55 } }"""
    return svg(900, 260, "Bhanu Pratap Shukla: Backend Developer, AI, Computer Vision, Spatial Computing", body, css, card=False)


def footer() -> str:
    body = f"""<defs><clipPath id="round"><rect width="900" height="110" rx="10"/></clipPath></defs>
<g clip-path="url(#round)"><rect width="900" height="110" fill="{BG}"/>{waves(80, 18, 110)}</g>
{text(450, 44, "Stay curious. Build intelligently. Engineer beyond limits.", 17, "muted", "middle")}"""
    return svg(900, 110, "Stay curious. Build intelligently. Engineer beyond limits.", body, WAVE_CSS, card=False)


def typing() -> str:
    lines = [
        "Backend Developer | Python | FastAPI | Django",
        "Building RAG, LLM and Vector Database Systems",
        "Computer Vision | OpenCV | Spatial Analytics",
        "Geospatial Intelligence | Data Processing | Automation",
        "AWS Cloud | CI/CD | Scalable APIs",
        "Security Tools | Automation | Open Source",
    ]
    slot, total, char = 4, 4 * len(lines), 12.6
    body, css = "", ""
    for i, line in enumerate(lines):
        n, w = len(line), len(line) * char
        x = 450 - w / 2
        a, b, c, d = (round((i * slot + s) / total * 100, 3) for s in (0, 1.7, 3.2, 3.9))
        start = "0%, " if a else ""
        css += f"""
@keyframes c{i} {{ {start}{a}% {{ transform: scaleX(0); animation-timing-function: steps({n}) }}
 {b}% {{ transform: scaleX(1) }} {c}% {{ transform: scaleX(1); animation-timing-function: steps({n}) }} {d}%, 100% {{ transform: scaleX(0) }} }}
@keyframes k{i} {{ {start}{a}% {{ transform: none; animation-timing-function: steps({n}) }}
 {b}% {{ transform: translateX({w:.1f}px) }} {c}% {{ transform: translateX({w:.1f}px); animation-timing-function: steps({n}) }} {d}%, 100% {{ transform: none }} }}
@keyframes v{i} {{ 0% {{ opacity: {int(i == 0)} }} {a}% {{ opacity: 1 }} {round((i+1)*slot/total*100, 3)}%, 100% {{ opacity: 0 }} }}
#r{i} {{ transform-origin: {x:.1f}px 0; animation: c{i} {total}s linear infinite }}
#k{i} {{ animation: k{i} {total}s linear infinite }}
#g{i} {{ opacity: {int(i == 0)}; animation: v{i} {total}s step-end infinite }}"""
        body += f"""<clipPath id="p{i}"><rect id="r{i}" x="{x:.1f}" y="8" width="{w:.1f}" height="40"/></clipPath>
<g id="g{i}"><g clip-path="url(#p{i})"><text class="mono" x="{x:.1f}" y="35" font-size="21" font-weight="600" textLength="{w:.1f}" style="fill:{ACCENT}">{escape(line)}</text></g>
<rect id="k{i}" x="{x+3:.1f}" y="15" width="2" height="26" fill="{INK}"/></g>"""
    return svg(900, 56, "; ".join(lines), f'<rect width="900" height="56" rx="10" fill="{BG}"/>{body}', css, card=False)


# ---------------------------------------------------------------- Data cards

def stats_card(d: dict, today: date) -> str:
    tiles = [(f"Contributions in {today.year}", d["years"].get(today.year, 0)), ("Total contributions", sum(d["years"].values())), ("Followers", d["followers"])]
    body = f'<path d="M300 34V106M600 34V106" stroke="{LINE}"/>'
    for i, (label, value) in enumerate(tiles):
        x = 150 + i * 300
        body += (f'<g class="in" {delay(i*.1)}>' + text(x, 74, f"{value:,}", 42, anchor="middle", weight=700)
                 + text(x, 104, label, 15, "muted", "middle") + "</g>")
    return svg(900, 140, "GitHub statistics: " + ", ".join(f"{l} {v:,}" for l, v in tiles), body)


def streak_card(d: dict, today: date) -> str:
    current, longest = streaks(d["days"], today)

    def span(s):
        if not s[0]:
            return "No active streak"
        f = lambda v: f"{v:%b} {v.day}, {v.year}"
        return f(s[1]) if s[1] == s[2] else f"{f(s[1])} - {f(s[2])}"

    active = [k for k, v in d["days"].items() if v]
    since = f"Since {min(active)[:4]}" if active else ""
    columns = [(150, "Active days", len(active), since),
               (750, "Longest streak", longest[0], span(longest))]
    body = "".join(
        f'<g class="in" {delay(.2+i*.3)}>' + text(x, 88, f"{v:,}", 40, anchor="middle", weight=700)
        + text(x, 122, label, 16, anchor="middle", weight=600) + text(x, 146, note, 13, "muted", "middle") + "</g>"
        for i, (x, label, v, note) in enumerate(columns)
    )
    share = min(current[0] / longest[0], 1) * 100 if longest[0] else 0
    arc = (f'<circle class="ring" cx="450" cy="74" r="46" fill="none" stroke="{ACCENT}" stroke-width="6" stroke-linecap="round" '
           f'pathLength="100" stroke-dasharray="{share:.1f} 100" transform="rotate(-90 450 74)"/>') if share else ""
    body += f"""<path d="M300 34V156M600 34V156" stroke="{LINE}"/>
<circle cx="450" cy="74" r="46" fill="none" stroke="{LINE}" stroke-width="6"/>{arc}
<g class="in">{text(450, 87, current[0], 36, anchor="middle", weight=700)}{text(450, 148, "Current streak", 16, anchor="middle", weight=600)}{text(450, 170, span(current), 13, "muted", "middle")}</g>"""
    css = ".ring { animation: ring 1.2s ease-out both } @keyframes ring { from { stroke-dasharray: 0 100 } }"
    return svg(900, 188, f"Current streak {current[0]} days, longest streak {longest[0]} days, {len(active)} active days", body, css)


def languages_card(d: dict) -> str:
    ranked = sorted(d["languages"].items(), key=lambda kv: (-kv[1], kv[0]))
    total = sum(d["languages"].values()) or 1
    rows = [(n, s, SERIES[i]) for i, (n, s) in enumerate(ranked[:5])]
    if ranked[5:]:
        rows.append(("Other", sum(s for _, s in ranked[5:]), OTHER))
    body = text(24, 38, "Languages in public repos", 17, weight=600)
    for i, (name, size, color) in enumerate(rows):
        y, pct = 66 + i * 29, size / total * 100
        shown = f"{pct:.1f}%" if pct >= .1 else "<0.1%"
        body += (f'<g class="in" {delay(i*.1)}>' + text(24, y + 5, name, 14)
                 + text(416, y + 5, shown, 14, "muted", "end") + "</g>"
                 f'<rect x="130" y="{y-5}" width="220" height="10" rx="4" fill="{PANEL}"/>'
                 f'<rect class="bar" x="130" y="{y-5}" width="{max(220*pct/100, 3):.1f}" height="10" rx="4" fill="{color}" {delay(.2+i*.12)}/>')
    css = ".bar { transform-box: fill-box; transform-origin: left; animation: grow 1.1s cubic-bezier(.2,.8,.2,1) both } @keyframes grow { from { transform: scaleX(0) } }"
    return svg(440, 236, "Languages: " + ", ".join(f"{n} {s/total:.1%}" for n, s, _ in rows), body, css)


def years_card(d: dict) -> str:
    years = sorted(d["years"].items())[-6:]
    peak = max((v for _, v in years), default=0) or 1
    step = 392 / max(len(years), 1)
    body = text(24, 38, "Contributions per year", 17, weight=600) + f'<path d="M24 200H416" stroke="{LINE}"/>'
    for i, (year, value) in enumerate(years):
        x, h = 24 + step * (i + .5), 112 * value / peak
        r = min(4, h)
        body += (f'<path class="col" d="M{x-18:.1f} 200v{-(h-r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}h{36-2*r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{h-r:.1f}z" fill="{SERIES[0]}" {delay(i*.12)}/>'
                 f'<g class="in" {delay(.4+i*.12)}>' + text(f"{x:.1f}", f"{192-h:.1f}", f"{value:,}", 14, anchor="middle", weight=600)
                 + text(f"{x:.1f}", 220, year, 13, "muted", "middle") + "</g>")
    css = ".col { transform-origin: 0 200px; animation: rise 1.1s cubic-bezier(.2,.8,.2,1) both } @keyframes rise { from { transform: scaleY(0) } }"
    return svg(440, 236, "Contributions per year: " + ", ".join(f"{y}: {v:,}" for y, v in years), body, css)


def activity_card(d: dict, today: date) -> str:
    first = today - timedelta(days=52 * 7 - 1)
    weeks = [(first + timedelta(days=7 * w),
              sum(d["days"].get((first + timedelta(days=7 * w + i)).isoformat(), 0) for i in range(7)))
             for w in range(52)]
    peak = max(v for _, v in weeks)
    tick = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 250, 500, 1000, 5000) if s * 4 >= peak)
    top, left, right, base, height = tick * 4, 56, 876, 236, 160
    points = [(left + (right - left) * i / 51, base - height * v / top) for i, (_, v) in enumerate(weeks)]
    line = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    body = text(24, 38, "Contributions per week, last 12 months", 17, weight=600)
    for t in range(5):
        y = base - height * t / 4
        body += f'<path d="M{left} {y}H{right}" stroke="{LINE}" opacity=".7"/>' + text(left - 10, y + 4, tick * t, 12, "muted", "end")
    for i, (start, _) in enumerate(weeks):
        if i and start.month != weeks[i - 1][0].month and i < 50:
            body += text(f"{points[i][0]:.1f}", 258, f"{start:%b}", 12, "muted", "middle")
    body += f"""<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".3"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient></defs>
<path class="area" d="{line} L{right} {base} L{left} {base}Z" fill="url(#fill)"/>
<path class="line" d="{line}" fill="none" stroke="{ACCENT}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" stroke-opacity=".6"/>
<path class="trace" d="{line}" fill="none" stroke="{INK}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" pathLength="100"/>
<g class="head" style="offset-path:path('{line}')"><circle r="10" fill="{ACCENT}" opacity=".3"/><circle r="4.5" fill="{INK}"/></g>"""
    if peak:
        i = max(range(52), key=lambda n: weeks[n][1])
        x, y = points[i]
        anchor = "end" if x > 700 else "start"
        label = f"{peak} in the week of {weeks[i][0]:%b} {weeks[i][0].day}"
        body += (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{ACCENT}" stroke="{BG}" stroke-width="2"/>'
                 + text(f"{x + (-12 if anchor == 'end' else 12):.1f}", f"{y-8:.1f}", label, 13, "in", anchor, 600))
    css = """.area { animation: breathe 4s ease-in-out infinite alternate } @keyframes breathe { from { opacity: .55 } }
.trace { opacity: 0; stroke-dasharray: 10 200; animation: trace 9s linear infinite }
@keyframes trace { 0% { opacity: 1; stroke-dashoffset: 10 } 100% { opacity: 1; stroke-dashoffset: -90 } }
.head { opacity: 0; offset-rotate: 0deg; animation: head 9s linear infinite }
@keyframes head { from { opacity: 1; offset-distance: 0% } to { opacity: 1; offset-distance: 100% } }"""
    return svg(900, 276, f"Weekly contributions over the last 12 months, {sum(v for _, v in weeks):,} in total", body, css)


# ---------------------------------------------------------------- Skill cards

STACKS = {
    "languages": [
        ("Python", "python", "#4B9CD3"), ("Django", "django", "#2BB37B"), ("FastAPI", "fastapi", "#05B8A0"),
        ("Flask", "flask", INK), ("Django REST Framework", "django", "#F0524F"), ("Django CMS", "django", "#2BB37B"),
        ("Async Python", "python", "#FFD43B"), ("REST API", None, CYAN), ("WebSocket", "socketdotio", INK)],
    "ai": [
        ("Ollama", "ollama", INK), ("LangChain", "langchain", "#3FBF9B"), ("Hugging Face", "huggingface", "#FFD21E"),
        ("Embeddings", None, VIOLET), ("ChromaDB", None, "#FF6B35"), ("Qdrant", None, "#F0436A"),
        ("Semantic Search", "elasticsearch", CYAN), ("Document Intelligence", None, AMBER), ("OpenCV", "opencv", "#8F7BFF"),
        ("Image Processing", None, GREEN), ("Object Detection", None, PINK), ("PyTorch", "pytorch", "#EE4C2C")],
    "geospatial": [
        ("Georeferencing", "openstreetmap", "#38A3E0"), ("Photogrammetry", None, VIOLET), ("Spatial Computing", "googleearth", CYAN),
        ("Point Clouds", None, CYAN), ("Aerial Data Systems", "dji", PINK), ("GDAL", "osgeo", "#5CAE58"), ("PDAL", None, "#5B8DEF"),
        ("QGIS", "qgis", "#7CB342"), ("CesiumJS", "cesium", "#6CADDF"), ("OpenDroneMap", None, "#2FB5A8"), ("GeoPandas", "pandas", "#1FBF75")],
    "cloud": [
        ("AWS Lambda", "awslambda", AMBER), ("Amazon S3", "amazons3", "#6CC24A"), ("Amazon EC2", "amazonec2", AMBER),
        ("API Gateway", "amazonapigateway", "#FF4F8B"), ("CloudFront", "amazonaws", "#A78BFA"), ("AWS IAM", "amazonaws", "#F0524F"),
        ("Docker", "docker", "#2496ED"), ("GitHub Actions", "githubactions", "#4C9BFF"), ("Git", "git", "#F05032"),
        ("Linux", "linux", "#FCC624"), ("Nginx", "nginx", "#22B45A"), ("PostgreSQL", "postgresql", "#6C9BE0"),
        ("MySQL", "mysql", "#4FA3C7"), ("SQLite", "sqlite", "#4FB3E8"), ("MongoDB", "mongodb", "#47A248")],
    "security": [
        ("Nmap", None, CYAN), ("OpenVAS", None, GREEN), ("Vulnerability Scanning", None, "#F0524F"),
        ("Security Automation", None, VIOLET), ("API Security", "owasp", "#38A3E0")],
}


def stack_card(title: str, chips: list) -> str:
    size, char, gap = 15, 9.03, 10
    rows, row, used = [], [], 0
    for label, name, color in chips:
        w = len(label) * char + 54
        if used + w > 860:
            rows.append((row, used - gap))
            row, used = [], 0
        row.append((label, name, color, w))
        used += w + gap
    rows.append((row, used - gap))
    body, n = "", 0
    for r, (row, width) in enumerate(rows):
        x, y = 450 - width / 2, 20 + r * 50
        for label, name, color, w in row:
            mark = icon(name, x + 14, y + 11, 18, color) if name else f'<circle cx="{x+23:.1f}" cy="{y+20}" r="5" fill="{color}"/>'
            body += (f'<g class="in" {delay(n*.04)}><rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="40" rx="8" fill="{PANEL}" '
                     f'stroke="{LINE}"/>{mark}'
                     f'<text class="mono" x="{x+40:.1f}" y="{y+25}" font-size="{size}" textLength="{len(label)*char:.1f}">{escape(label)}</text></g>')
            x, n = x + w + gap, n + 1
    return svg(900, 30 + len(rows) * 50, f"{title}: " + ", ".join(c[0] for c in chips), body)


def core_card() -> str:
    items = [("OpenCV", "opencv", "#8F7BFF"), ("AWS Cloud", "amazonaws", AMBER), ("Georeferencing", "openstreetmap", "#38A3E0"),
             ("Spatial", "googleearth", CYAN), ("RAG", "elasticsearch", GREEN), ("LLM", "ollama", INK), ("Vector DB", None, PINK)]
    strip = ""
    for i, (label, name, color) in enumerate(items):
        x = 8 + i * 128
        # Simple Icons has no vector database mark, so draw a database cylinder.
        mark = icon(name, x + 38, 34, 40, color) if name else (
            f'<g fill="none" stroke="{color}" stroke-width="3"><ellipse cx="{x+58}" cy="41" rx="17" ry="6"/>'
            f'<path d="M{x+41} 41v26c0 8 34 8 34 0v-26M{x+41} 54c0 8 34 8 34 0"/></g>')
        strip += (f'<g class="in" {delay(i*.07)}><rect x="{x}" y="16" width="116" height="104" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
                  f'<rect class="lit" x="{x}" y="16" width="116" height="104" rx="8" fill="{color}" fill-opacity=".1" stroke="{color}" {delay(i)}/>'
                  f'<g class="lift" {delay(i)}>{mark}</g>' + text(x + 58, 104, label, 14, anchor="middle", weight=600) + "</g>")
    # Each tile lights up in turn, one second apart.
    css = """.lit { opacity: 0; animation: lit 7s ease-in-out infinite } @keyframes lit { 0%, 30%, 100% { opacity: 0 } 12%, 18% { opacity: 1 } }
.lift { animation: lift 7s ease-in-out infinite } @keyframes lift { 0%, 30%, 100% { transform: none } 15% { transform: translateY(-5px) } }"""
    return svg(900, 136, "Core technology: OpenCV, AWS Cloud, Georeferencing, Spatial Computing, RAG, LLM, Vector DB", strip, css)


def art_ai(color: str) -> str:
    layers = [[(40, y) for y in (52, 92, 132)], [(105, y) for y in (36, 73, 111, 148)],
              [(170, y) for y in (36, 73, 111, 148)], [(235, y) for y in (70, 114)]]
    links = "".join(f"M{a[0]} {a[1]}L{b[0]} {b[1]}" for one, two in zip(layers, layers[1:]) for a in one for b in two)
    body = f'<path d="{links}" stroke="{color}" stroke-opacity=".18"/>'
    for i, route in enumerate([(0, 1, 0, 0), (1, 2, 3, 1), (2, 0, 1, 0), (0, 3, 2, 1), (1, 1, 1, 1)]):
        path = "L".join(f"{layers[n][k][0]} {layers[n][k][1]}" for n, k in enumerate(route))
        body += packet("M" + path, INK, 4, -i * .8)
    return body + "".join(f'<circle class="node" cx="{x}" cy="{y}" r="6" fill="{color}" {delay(n * .5)}/>'
                          for n, layer in enumerate(layers) for x, y in layer)


def art_spatial(color: str) -> str:
    """A drone sweeps over a point cloud; points brighten as the beam passes."""
    points = ""
    for col in range(16):
        dots = "".join(
            f'<circle cx="{30 + col * 14}" cy="{112 + row * 12 - 16 * math.sin(col * .55 + row * .5) * (1 - row * .12):.1f}" r="{1.5 + row * .2:.1f}"/>'
            for row in range(5))
        points += f'<g class="pt" fill="{color}" {delay(-10 + col * 5 / 16)}>{dots}</g>'
    beam = f'<path d="M-2 10L-16 118H16L2 10Z" fill="{color}" opacity=".16"/>'
    return points + f'<g class="scan">{beam}{drone(INK)}</g>'


def art_backend(color: str) -> str:
    boxes = [(16, 74, "Client"), (102, 74, "API"), (188, 30, "Worker"), (188, 118, "Data")]
    routes = ["M80 92H102", "M166 86C180 86 174 48 188 48", "M166 98C180 98 174 136 188 136"]
    body = f'<path d="{"".join(routes)}" fill="none" stroke="{color}" stroke-opacity=".5" stroke-width="1.5"/>'
    body += "".join(packet(path, INK, s, -i * .7) for i, (path, s) in enumerate([
        (routes[0], 1.6), (routes[1], 2.2), (routes[2], 2.2), ("M188 136C174 136 180 98 166 98", 2.6)]))
    return body + "".join(
        f'<rect x="{x}" y="{y}" width="64" height="36" rx="7" fill="{PANEL}" stroke="{color}"/>' + text(x + 32, y + 23, label, 13, anchor="middle", weight=600)
        for x, y, label in boxes)


def art_cloud(color: str) -> str:
    body = f'<path d="M66 84H110M158 84H202" stroke="{LINE}" stroke-width="2"/>'
    for i, label in enumerate(("Build", "Test", "Deploy")):
        x = 42 + i * 92
        body += (f'<circle cx="{x}" cy="84" r="24" fill="{PANEL}" stroke="{LINE}" stroke-width="3"/>'
                 f'<circle class="stage s{i}" cx="{x}" cy="84" r="24" fill="none" stroke="{color}" stroke-width="3" pathLength="100" transform="rotate(-90 {x} 84)"/>'
                 f'<path class="done d{i}" d="M{x-9} 84l6 7 12-13" fill="none" stroke="{INK}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'
                 + text(x, 134, label, 13, "muted", "middle"))
    return body


DOMAINS = {
    "ai": (art_ai, "AI & Intelligent Systems", CYAN, [
        "Retrieval-Augmented Generation", "Local Large Language Models", "Vector database integration",
        "Semantic search systems", "Document intelligence", "Automated report generation", "NLP processing pipelines"]),
    "spatial": (art_spatial, "Spatial Data & Visual Intelligence", VIOLET, [
        "Location-aware image processing", "Spatially referenced visual data", "High-density spatial data processing",
        "Large-scale format conversion", "Web-based spatial visualization", "Multi-view image reconstruction",
        "Automated visual inspection"]),
    "backend": (art_backend, "Backend Engineering", GREEN, [
        "FastAPI microservices", "Django applications", "Django REST Framework", "Asynchronous APIs",
        "WebSocket systems", "Data-processing pipelines", "Third-party integrations"]),
    "cloud": (art_cloud, "Cloud & DevOps", AMBER, [
        "AWS Lambda", "Amazon S3", "EC2 deployment", "API Gateway", "CloudFront", "Docker", "GitHub Actions CI/CD"]),
}


def domain_card(art, title: str, color: str, items: list[str]) -> str:
    """Animated diagram on the left, capabilities in two columns on the right."""
    body = (f'<path d="M1 10.5a10 10 0 0 1 10 -10H276V183.5H11a10 10 0 0 1 -10 -10Z" fill="{color}" fill-opacity=".05"/>'
            f'<path d="M276 1V183" stroke="{LINE}"/>{art(color)}' + text(304, 42, title, 20, weight=700))
    for i, item in enumerate(items):
        x, y = 304 + i // 4 * 296, 78 + i % 4 * 28
        body += f'<rect x="{x}" y="{y-8}" width="6" height="6" rx="1.5" fill="{color}"/>' + text(x + 16, y, item, 15)
    css = MOTION_CSS + """.pt { opacity: .4; animation: pt 10s linear infinite } @keyframes pt { 0%, 12%, 100% { opacity: .4 } 3% { opacity: 1 } }
.scan { transform: translate(135px, 30px); animation: scan 10s linear infinite }
@keyframes scan { 0% { transform: translate(30px, 30px) } 50% { transform: translate(247px, 30px) } 100% { transform: translate(30px, 30px) } }
.stage { stroke-dasharray: 100 100 }"""
    for i in range(3):  # stages complete one after another, hold, then restart
        a, b = 4 + i * 22, 22 + i * 22
        css += f"""
.s{i} {{ animation: s{i} 7s linear infinite }} .d{i} {{ animation: d{i} 7s linear infinite }}
@keyframes s{i} {{ 0%, {a}% {{ stroke-dasharray: 0 100; opacity: 1 }} {b}%, 92% {{ stroke-dasharray: 100 100; opacity: 1 }} 98%, 100% {{ stroke-dasharray: 100 100; opacity: 0 }} }}
@keyframes d{i} {{ 0%, {b}% {{ opacity: 0 }} {b+3}%, 92% {{ opacity: 1 }} 98%, 100% {{ opacity: 0 }} }}"""
    return svg(900, 184, f"{title}: " + ", ".join(items), body, css)


def projects_card() -> str:
    pen = 'fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    chip = "M-5 -14v-5M5 -14v-5M-5 14v5M5 14v5M-14 -5h-5M-14 5h-5M14 -5h5M14 5h5"
    areas = [
        ("RAG Reporting", "LLM + Vector DB", CYAN, lambda c: f'<path {pen} stroke="{c}" d="M-12 -17H5L13 -9V17H-12ZM5 -17V-9H13M-6 -2H7M-6 4H7M-6 10H2"/>'),
        ("3D Mapping", "Point Clouds", VIOLET, lambda c: f'<path {pen} stroke="{c}" d="M0 -18L16 -9V9L0 18L-16 9V-9ZM-16 -9L0 0L16 -9M0 0V18"/>'),
        ("Drone Systems", "Flight Planning", PINK, drone),
        ("Embedded Firmware", "Drone Camera Firmware", GREEN, lambda c: f'<path {pen} stroke="{c}" d="{chip}"/><rect {pen} stroke="{c}" x="-14" y="-14" width="28" height="28" rx="4"/><circle {pen} stroke="{c}" r="6"/><circle class="node" r="2.5" fill="{c}" style="animation-duration:1.6s"/>'),
        ("AWS Backends", "Serverless APIs", AMBER, lambda c: f'<path {pen} stroke="{c}" d="M-11 11A8 8 0 0 1 -12 -5A12 12 0 0 1 11 -7A9 9 0 0 1 12 11Z"/>'),
    ]
    body = ""
    for i, (title, note, color, art) in enumerate(areas):
        x = 14 + i * 176
        body += (f'<rect x="{x}" y="16" width="168" height="128" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
                 f'<rect class="lit" x="{x}" y="16" width="168" height="128" rx="8" fill="{color}" fill-opacity=".08" stroke="{color}" {delay(i*1.2)}/>'
                 f'<g transform="translate({x+84} 54)"><g class="lift" {delay(i*1.2)}>{art(color)}</g></g>'
                 + text(x + 84, 104, title, 16, anchor="middle", weight=700) + text(x + 84, 126, note, 13, "muted", "middle"))
    css = MOTION_CSS + """.lit { opacity: 0; animation: lit 6s ease-in-out infinite } @keyframes lit { 0%, 36%, 100% { opacity: 0 } 14%, 22% { opacity: 1 } }
.lift { animation: lift 6s ease-in-out infinite } @keyframes lift { 0%, 36%, 100% { transform: none } 18% { transform: translateY(-4px) } }"""
    return svg(900, 160, "Project areas: " + ", ".join(f"{a[0]} ({a[1]})" for a in areas), body, css)


def button(label: str, name: str, color: str) -> str:
    w = round(len(label) * 9.03 + 64)
    body = f"""<rect x=".5" y=".5" width="{w-1}" height="41" rx="8" fill="{PANEL}" stroke="{LINE}"/>{icon(name, 16, 12, 18, color)}
<text class="mono" x="44" y="26" font-size="15" font-weight="600" textLength="{len(label)*9.03:.1f}">{escape(label)}</text>"""
    return svg(w, 42, label, body, card=False)


# ---------------------------------------------------------------- Entry point

def render(data: dict, today: date) -> dict[str, str]:
    cards = {
        "header": header(), "typing": typing(), "footer": footer(), "core": core_card(), "projects": projects_card(),
        "stats": stats_card(data, today), "streak": streak_card(data, today), "languages": languages_card(data),
        "contribution-counts": years_card(data), "activity": activity_card(data, today),
        "button-github": button("GitHub", "github", INK), "button-linkedin": button("LinkedIn", "linkedin", "#3B9EFF"),
        "button-projects": button("Projects", "git", CYAN),
    }
    cards |= {f"stack-{key}": stack_card(key.capitalize(), chips) for key, chips in STACKS.items()}
    cards |= {f"domain-{key}": domain_card(*value) for key, value in DOMAINS.items()}
    return cards


def write(cards: dict[str, str]) -> None:
    ASSETS.mkdir(exist_ok=True)
    for name, content in cards.items():
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8")
    print(f"Wrote {len(cards)} cards to {ASSETS}")


if __name__ == "__main__":
    try:
        write(render(fetch(os.environ.get("PROFILE_USERNAME", "bhanushuklaa")), date.today()))
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
