"""Building blocks for the animated SVG cards."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

from .theme import BG, INK, LINE, MONO, MUTED, SANS

ICONS = json.loads((Path(__file__).parent / "icons.json").read_text(encoding="utf-8"))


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
