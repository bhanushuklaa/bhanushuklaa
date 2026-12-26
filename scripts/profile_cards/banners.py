"""Header, footer and typing banner."""
from __future__ import annotations

from html import escape

from .svg import MOTION_CSS, delay, drone, packet, svg, text
from .theme import ACCENT, BG, CYAN, INK, VIOLET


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
        "Embedded Firmware | Drone Cameras | Open Source",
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
