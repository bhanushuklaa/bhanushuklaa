"""Skills, engineering domains, projects and link buttons.

To change what the profile lists, edit STACKS, CURRENT_WORK, DOMAINS or the
items at the top of each card function.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from html import escape

from .svg import MOTION_CSS, delay, drone, icon, packet, svg, text
from .theme import AMBER, CYAN, GREEN, INK, LINE, PANEL, PINK, VIOLET

Art = Callable[[str], str]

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


def art_firmware(color: str) -> str:
    """Camera frames flow from the drone, through the firmware, to video."""
    routes = ["M124 66C96 72 72 78 72 96", "M96 120H176"]
    body = f'<path d="{"".join(routes)}" fill="none" stroke="{color}" stroke-opacity=".5" stroke-width="1.5"/>'
    body += "".join(packet(routes[i % 2], INK, 2.4, -i * .6) for i in range(4))
    body += f'<g transform="translate(138 46) scale(1.6)"><g class="hover">{drone(INK)}</g></g>'
    body += (f'<g fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round">'
             f'<path d="M60 96v-6M72 96v-6M84 96v-6M60 144v6M72 144v6M84 144v6M48 108h-6M48 120h-6M48 132h-6M96 108h6M96 132h6"/>'
             f'<rect x="48" y="96" width="48" height="48" rx="6" fill="{PANEL}"/><rect class="node" x="62" y="110" width="20" height="20" rx="3"/>'
             '<path d="M176 108v-10h12M222 98h12v10M234 132v10h-12M188 142h-12v-10"/></g>'
             '<circle class="node" cx="205" cy="120" r="5" fill="#F85149" style="animation-duration:1.6s"/>')
    return body + text(72, 170, "Firmware", 13, "muted", "middle") + text(205, 170, "Video", 13, "muted", "middle")


CURRENT_WORK = (art_firmware, "Drone Camera Firmware", GREEN, [
    "Embedded firmware development", "Drone camera systems", "Camera and sensor integration", "Image capture pipelines"])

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


def domain_card(art: Art, title: str, color: str, items: list[str], status: str = "") -> str:
    """Animated diagram on the left, capabilities in two columns on the right."""
    body = (f'<path d="M1 10.5a10 10 0 0 1 10 -10H276V183.5H11a10 10 0 0 1 -10 -10Z" fill="{color}" fill-opacity=".05"/>'
            f'<path d="M276 1V183" stroke="{LINE}"/>{art(color)}')
    top = 42
    if status:
        body += f'<circle class="node" cx="308" cy="42" r="4" fill="{color}"/>' + text(320, 47, status, 14, "muted")
        top = 80
    body += text(304, top, title, 20, weight=700)
    per_column = math.ceil(len(items) / 2)
    for i, item in enumerate(items):
        x, y = 304 + i // per_column * 296, top + 36 + i % per_column * 28
        body += f'<rect x="{x}" y="{y-8}" width="6" height="6" rx="1.5" fill="{color}"/>' + text(x + 16, y, item, 15)
    css = MOTION_CSS + """.pt { opacity: .4; animation: pt 10s linear infinite } @keyframes pt { 0%, 12%, 100% { opacity: .4 } 3% { opacity: 1 } }
.scan { transform: translate(135px, 30px); animation: scan 10s linear infinite }
@keyframes scan { 0% { transform: translate(30px, 30px) } 50% { transform: translate(247px, 30px) } 100% { transform: translate(30px, 30px) } }
.stage { stroke-dasharray: 100 100 }
.hover { animation: hover 2.4s ease-in-out infinite alternate } @keyframes hover { from { transform: translateY(-2px) } to { transform: translateY(3px) } }"""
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
