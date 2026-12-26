"""Generate every animated SVG used by the profile README.

Runs in GitHub Actions with the built-in GITHUB_TOKEN, so there is no server
to host and no personal token to expire. Nothing is written unless the GitHub
request succeeds, so a failed run leaves the previous cards in place.
"""
from __future__ import annotations

import json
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
CYAN, VIOLET, PINK, GREEN, AMBER = "#00E5FF", "#8B5CF6", "#FF006E", "#22C55E", "#FF9900"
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
            totalCount
            nodes { stargazerCount languages(first: 20) { edges { size node { name } } } }
          } } }""",
        {"login": login},
    )["user"]
    if not user:
        raise RuntimeError(f"GitHub user '{login}' was not found.")

    years = sorted(user["contributionsCollection"]["contributionYears"])
    fields = " ".join(
        f"""y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") {{
          totalCommitContributions totalPullRequestContributions totalIssueContributions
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
        "repos": user["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "commits": sum(c["totalCommitContributions"] for c in by_year.values()),
        "prs": sum(c["totalPullRequestContributions"] for c in by_year.values()),
        "issues": sum(c["totalIssueContributions"] for c in by_year.values()),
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
        f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="14" fill="{BG}" stroke="{LINE}"/>'
        f'<rect class="edge" x="1" y="1" width="{width-2}" height="{height-2}" rx="14" fill="none" '
        f'stroke="url(#accent)" stroke-width="2" pathLength="100"/>'
        if card else ""
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">
<title>{escape(label)}</title>
<defs><linearGradient id="accent" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CYAN}"/><stop offset=".5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/></linearGradient></defs>
<style>
text {{ font-family: {SANS}; fill: {INK} }}
.mono {{ font-family: {MONO} }}
.muted {{ fill: {MUTED} }}
.in {{ animation: in .7s ease-out both }}
.edge {{ stroke-dasharray: 22 28; animation: edge 9s linear infinite }}
@keyframes in {{ from {{ opacity: 0; transform: translateY(12px) }} to {{ opacity: 1; transform: none }} }}
@keyframes edge {{ to {{ stroke-dashoffset: -100 }} }}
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


# ---------------------------------------------------------------- Banner cards

def wave(y: int, amp: int, period: int, bottom: int) -> str:
    """A wave one period wider than the canvas, so sliding by a period loops."""
    path, x = f"M0 {y}", 0
    while x < 900 + period:
        path += f" q{period/4} {-amp} {period/2} 0 t{period/2} 0"
        x += period
    return f"{path} V{bottom} H0 Z"


WAVE_CSS = """
.w1 { animation: slide1 9s linear infinite } .w2 { animation: slide2 14s linear infinite }
.w3 { animation: slide1 19s linear infinite reverse }
@keyframes slide1 { to { transform: translateX(-450px) } }
@keyframes slide2 { to { transform: translateX(-900px) } }
"""


def header() -> str:
    dots = "".join(
        f'<circle class="dot" cx="{(i*137)%880+10}" cy="{(i*61)%150+14}" r="{1+i%3*.6}" '
        f'fill="{[CYAN, VIOLET, PINK][i%3]}" {delay(-(i*.37)%4)}/>' for i in range(34)
    )
    body = f"""<defs>
<clipPath id="round"><rect width="900" height="240" rx="16"/></clipPath>
<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" x2="900" y1="0" y2="0" spreadMethod="repeat">
<stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="{CYAN}"/><stop offset=".65" stop-color="#B69CFF"/><stop offset="1" stop-color="#fff"/>
<animateTransform attributeName="gradientTransform" type="translate" from="0" to="900" dur="7s" repeatCount="indefinite"/></linearGradient>
</defs><g clip-path="url(#round)"><rect width="900" height="240" fill="{BG}"/>{dots}
<path class="w3" d="{wave(186, 34, 450, 240)}" fill="{VIOLET}" opacity=".35"/>
<path class="w2" d="{wave(196, 26, 900, 240)}" fill="{PINK}" opacity=".35"/>
<path class="w1" d="{wave(208, 22, 450, 240)}" fill="{CYAN}" opacity=".45"/></g>
<g class="in">{text(450, 98, "BHANU PRATAP SHUKLA", 50, anchor="middle", weight=800, extra='style="fill:url(#shine)" letter-spacing="1"')}</g>
<g class="in" {delay(.4)}>{text(450, 136, "Backend Developer  |  AI  |  Computer Vision  |  Spatial Computing", 19, anchor="middle")}</g>"""
    css = WAVE_CSS + """.dot { animation: twinkle 4s ease-in-out infinite }
@keyframes twinkle { 50% { opacity: .15; transform: translateY(-7px) } }"""
    return svg(900, 240, "Bhanu Pratap Shukla: Backend Developer, AI, Computer Vision, Spatial Computing", body, css, card=False)


def footer() -> str:
    body = f"""<defs><clipPath id="round"><rect width="900" height="120" rx="16"/></clipPath></defs>
<g clip-path="url(#round)"><rect width="900" height="120" fill="{BG}"/>
<path class="w3" d="{wave(76, 30, 450, 120)}" fill="{VIOLET}" opacity=".35"/>
<path class="w2" d="{wave(84, 24, 900, 120)}" fill="{PINK}" opacity=".35"/>
<path class="w1" d="{wave(94, 18, 450, 120)}" fill="{CYAN}" opacity=".45"/></g>
{text(450, 38, "Stay curious. Build intelligently. Engineer beyond limits.", 18, "in", "middle", 600)}"""
    return svg(900, 120, "Stay curious. Build intelligently. Engineer beyond limits.", body, WAVE_CSS, card=False)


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
<g id="g{i}"><g clip-path="url(#p{i})"><text class="mono" x="{x:.1f}" y="35" font-size="21" font-weight="600" textLength="{w:.1f}" style="fill:{CYAN}">{escape(line)}</text></g>
<rect id="k{i}" x="{x+3:.1f}" y="15" width="3" height="26" fill="{PINK}"/></g>"""
    return svg(900, 56, "; ".join(lines), f'<rect width="900" height="56" rx="12" fill="{BG}"/>{body}', css, card=False)


# ---------------------------------------------------------------- Data cards

def stats_card(d: dict) -> str:
    tiles = [
        ("Contributions", sum(d["years"].values())), ("Commits", d["commits"]),
        ("Pull requests", d["prs"]), ("Issues", d["issues"]),
        ("Public repos", d["repos"]), ("Followers", d["followers"]),
    ]
    if d["stars"]:
        tiles[4:5] = [("Public repos", d["repos"]), ("Stars", d["stars"])]
    step = 868 / len(tiles)
    body = ""
    for i, (label, value) in enumerate(tiles):
        x = 16 + i * step
        body += (f'<g class="in" {delay(i*.12)}><rect x="{x+4:.1f}" y="18" width="{step-8:.1f}" height="94" rx="10" fill="{PANEL}"/>'
                 + text(f"{x+step/2:.1f}", 66, f"{value:,}", 33, anchor="middle", weight=700)
                 + text(f"{x+step/2:.1f}", 94, label, 14, "muted", "middle") + "</g>")
    return svg(900, 130, "GitHub statistics: " + ", ".join(f"{l} {v:,}" for l, v in tiles), body)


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
    arc = (f'<circle class="ring" cx="450" cy="74" r="46" fill="none" stroke="{CYAN}" stroke-width="6" stroke-linecap="round" '
           f'pathLength="100" stroke-dasharray="{share:.1f} 100" transform="rotate(-90 450 74)"/>') if share else ""
    body += f"""<path d="M300 34V156M600 34V156" stroke="{LINE}"/>
<circle class="pulse" cx="450" cy="74" r="46" fill="none" stroke="{CYAN}" stroke-width="2"/>
<circle cx="450" cy="74" r="46" fill="none" stroke="{LINE}" stroke-width="6"/>{arc}
<g class="in">{text(450, 87, current[0], 36, anchor="middle", weight=700)}{text(450, 148, "Current streak", 16, anchor="middle", weight=600)}{text(450, 170, span(current), 13, "muted", "middle")}</g>"""
    css = f""".ring {{ animation: ring 1.6s ease-out both }} .pulse {{ opacity: 0; transform-origin: 450px 74px; animation: pulse 2.8s ease-out infinite }}
@keyframes ring {{ from {{ stroke-dasharray: 0 100 }} }}
@keyframes pulse {{ from {{ opacity: .6; transform: scale(1) }} to {{ opacity: 0; transform: scale(1.35) }} }}"""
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
    body += f"""<defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".4"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient></defs>
<path class="area" d="{line} L{right} {base} L{left} {base}Z" fill="url(#fill)"/>
<path class="line" d="{line}" fill="none" stroke="{CYAN}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" pathLength="1"/>"""
    if peak:
        i = max(range(52), key=lambda n: weeks[n][1])
        x, y = points[i]
        anchor = "end" if x > 700 else "start"
        label = f"{peak} in the week of {weeks[i][0]:%b} {weeks[i][0].day}"
        body += (f'<circle class="ping" cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{CYAN}" style="transform-origin:{x:.1f}px {y:.1f}px"/>'
                 f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{CYAN}" stroke="{BG}" stroke-width="2"/>'
                 + text(f"{x + (-12 if anchor == 'end' else 12):.1f}", f"{y-8:.1f}", label, 13, "in", anchor, 600))
    css = """.line { stroke-dasharray: 1; animation: draw 3s ease-in-out both } .area { animation: fade 1.2s 2s ease-out both }
.ping { opacity: 0; animation: ping 2.4s ease-out infinite }
@keyframes draw { from { stroke-dashoffset: 1 } to { stroke-dashoffset: 0 } } @keyframes fade { from { opacity: 0 } }
@keyframes ping { from { opacity: .7; transform: scale(1) } to { opacity: 0; transform: scale(3.4) } }"""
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

DOMAINS = {
    "ai": ("AI & Intelligent Systems", CYAN, [
        "Retrieval-Augmented Generation", "Local Large Language Models", "Vector database integration",
        "Semantic search systems", "Document intelligence", "Automated report generation", "NLP processing pipelines"]),
    "spatial": ("Spatial Data & Visual Intelligence", VIOLET, [
        "Location-aware image processing", "Spatially referenced visual data", "High-density spatial data processing",
        "Large-scale format conversion", "Web-based spatial visualization", "Multi-view image reconstruction",
        "Automated visual inspection"]),
    "backend": ("Backend Engineering", GREEN, [
        "FastAPI microservices", "Django applications", "Django REST Framework", "Asynchronous APIs",
        "WebSocket systems", "Data-processing pipelines", "Third-party integrations"]),
    "cloud": ("Cloud & DevOps", AMBER, [
        "AWS Lambda", "Amazon S3", "EC2 deployment", "API Gateway", "CloudFront", "Docker", "GitHub Actions CI/CD"]),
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
            body += (f'<g class="in" {delay(n*.07)}><rect class="chip" x="{x:.1f}" y="{y}" width="{w:.1f}" height="40" rx="9" fill="{PANEL}" '
                     f'stroke="{color}" {delay(n*.35)}/>{mark}'
                     f'<text class="mono" x="{x+40:.1f}" y="{y+25}" font-size="{size}" textLength="{len(label)*char:.1f}">{escape(label)}</text></g>')
            x, n = x + w + gap, n + 1
    css = f""".chip {{ stroke-opacity: .35; animation: glow {max(n*.35, 3):.2f}s ease-in-out infinite }}
@keyframes glow {{ 0%, 30%, 100% {{ stroke-opacity: .35; stroke-width: 1 }} 12% {{ stroke-opacity: 1; stroke-width: 2.5 }} }}"""
    return svg(900, 30 + len(rows) * 50, f"{title}: " + ", ".join(c[0] for c in chips), body, css)


def core_card() -> str:
    items = [("OpenCV", "opencv", "#8F7BFF"), ("AWS Cloud", "amazonaws", AMBER), ("Georeferencing", "openstreetmap", "#38A3E0"),
             ("Spatial", "googleearth", CYAN), ("RAG", "elasticsearch", GREEN), ("LLM", "ollama", INK), ("Vector DB", None, PINK)]
    strip = ""
    for i in range(14):
        label, name, color = items[i % 7]
        x = 6 + i * 128
        # Simple Icons has no vector database mark, so draw a database cylinder.
        mark = icon(name, x + 38, 34, 40, color) if name else (
            f'<g fill="none" stroke="{color}" stroke-width="3"><ellipse cx="{x+58}" cy="41" rx="17" ry="6"/>'
            f'<path d="M{x+41} 41v26c0 8 34 8 34 0v-26M{x+41} 54c0 8 34 8 34 0"/></g>')
        strip += f'<rect x="{x}" y="16" width="116" height="104" rx="12" fill="{PANEL}" stroke="{LINE}"/>{mark}' + text(x + 58, 104, label, 14, anchor="middle", weight=600)
    body = f'<defs><clipPath id="view"><rect x="3" y="3" width="894" height="130" rx="12"/></clipPath></defs><g clip-path="url(#view)"><g class="strip">{strip}</g></g>'
    css = ".strip { animation: strip 26s linear infinite } @keyframes strip { to { transform: translateX(-896px) } }"
    return svg(900, 136, "Core technology: OpenCV, AWS Cloud, Georeferencing, Spatial Computing, RAG, LLM, Vector DB", body, css)


def domain_card(title: str, color: str, items: list[str]) -> str:
    body = text(24, 40, title, 19, weight=700) + f'<rect class="rule" x="24" y="54" width="392" height="2" fill="{color}"/>'
    for i, item in enumerate(items):
        y = 84 + i * 28
        body += (f'<g class="in" {delay(.2+i*.1)}><rect class="tick" x="26" y="{y-9}" width="8" height="8" rx="2" fill="{color}" {delay(i*.4)}/>'
                 + text(46, y, item, 15) + "</g>")
    css = """.rule { transform-origin: 24px 0; animation: rule 1s ease-out both } @keyframes rule { from { transform: scaleX(0) } }
.tick { transform-box: fill-box; transform-origin: center; animation: tick 2.8s ease-in-out infinite } @keyframes tick { 0%, 40%, 100% { transform: none } 20% { transform: rotate(90deg) scale(1.5) } }"""
    return svg(440, 278, f"{title}: " + ", ".join(items), body, css)


def projects_card() -> str:
    areas = [("RAG Reporting", "LLM + Vector DB", CYAN), ("3D Mapping", "Point Clouds", VIOLET),
             ("Drone Systems", "Flight Planning", PINK), ("AWS Backends", "Serverless APIs", AMBER)]
    body = ""
    for i, (title, note, color) in enumerate(areas):
        x = 18 + i * 217
        body += (f'<g class="in" {delay(i*.15)}><g class="float" {delay(-i*.9)}><rect x="{x}" y="22" width="207" height="86" rx="10" fill="{PANEL}"/>'
                 f'<rect x="{x}" y="36" width="4" height="58" rx="2" fill="{color}"/>'
                 + text(x + 22, 60, title, 18, weight=700) + text(x + 22, 86, note, 14, "muted") + "</g></g>")
    css = ".float { animation: float 4s ease-in-out infinite } @keyframes float { 50% { transform: translateY(-5px) } }"
    return svg(900, 128, "Project areas: " + ", ".join(f"{t} ({n})" for t, n, _ in areas), body, css)


def button(label: str, name: str, color: str) -> str:
    w = round(len(label) * 9.03 + 64)
    body = f"""<defs><clipPath id="b"><rect width="{w}" height="42" rx="10"/></clipPath></defs>
<g clip-path="url(#b)"><rect width="{w}" height="42" fill="{PANEL}"/><path class="sheen" d="M-60 0h34l-14 42h-34z" fill="#fff" opacity=".16"/></g>
<rect x="1" y="1" width="{w-2}" height="40" rx="9" fill="none" stroke="{color}" stroke-width="1.5"/>{icon(name, 16, 12, 18, color)}
<text class="mono" x="44" y="26" font-size="15" font-weight="600" textLength="{len(label)*9.03:.1f}">{escape(label)}</text>"""
    css = f".sheen {{ animation: sheen 4s ease-in-out infinite }} @keyframes sheen {{ 0%, 40% {{ transform: none }} 80%, 100% {{ transform: translateX({w+120}px) }} }}"
    return svg(w, 42, label, body, css, card=False)


# ---------------------------------------------------------------- Entry point

def render(data: dict, today: date) -> dict[str, str]:
    cards = {
        "header": header(), "typing": typing(), "footer": footer(), "core": core_card(), "projects": projects_card(),
        "stats": stats_card(data), "streak": streak_card(data, today), "languages": languages_card(data),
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
