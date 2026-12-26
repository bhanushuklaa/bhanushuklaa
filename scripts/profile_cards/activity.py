"""Cards drawn from live GitHub data."""
from __future__ import annotations

from datetime import date, timedelta

from .svg import delay, svg, text
from .theme import ACCENT, BG, INK, LINE, OTHER, PANEL, SERIES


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
