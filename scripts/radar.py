"""Activity radar: one blip per visible project, its ring given by the age of its last push.

The angle and the position inside the ring come from a hash of the name, so a blip stays in place
until its project crosses a ring. The sweep lights each blip as it passes over it.
"""

from __future__ import annotations

import math
import zlib
from datetime import date

from projects import RINGS, Project, flight_code, push_date, ring
from svg import document, esc, fade_in, flap, glow, led, truncate

WIDTH, HEIGHT = 960, 340
CX, CY, RADIUS = 180, 176, 140
RING_RADII = (28, 62, 96, 124, 140)  # Outer radius of each ring, from the center
SWEEP = 6.0  # Seconds per turn
LIST_X, LIST_ROWS = 360, 6


def blip_position(project: Project, ring_index: int) -> tuple[float, float, float]:
    """(x, y, angle in degrees, clockwise from 3 o'clock) inside the ring of the project."""
    seed = zlib.crc32(project.full_name.encode())
    angle = seed % 360
    inner = RING_RADII[ring_index - 1] if ring_index else 6
    outer = RING_RADII[ring_index]
    radius = inner + (outer - inner) * (0.25 + 0.5 * ((seed >> 9) % 1000) / 1000)
    rad = math.radians(angle)
    return CX + radius * math.cos(rad), CY + radius * math.sin(rad), angle


def scope(theme: dict) -> list[str]:
    out = [f'<circle cx="{CX}" cy="{CY}" r="{RADIUS}" fill="{theme["panel"]}" fill-opacity="0.8"/>']
    for radius, (_, label) in zip(RING_RADII, RINGS):
        out.append(f'<circle cx="{CX}" cy="{CY}" r="{radius}" fill="none" stroke="{theme["teal"]}" '
                   f'stroke-opacity="0.35"/>')
        if label != RINGS[-1][1]:
            out.append(f'<text x="{CX + 4}" y="{CY - radius + 11}" font-size="8" letter-spacing="1" '
                       f'fill="{theme["muted"]}">{esc(label)}</text>')
    out.append(f'<line x1="{CX - RADIUS}" y1="{CY}" x2="{CX + RADIUS}" y2="{CY}" stroke="{theme["teal"]}" '
               f'stroke-opacity="0.2"/>')
    out.append(f'<line x1="{CX}" y1="{CY - RADIUS}" x2="{CX}" y2="{CY + RADIUS}" stroke="{theme["teal"]}" '
               f'stroke-opacity="0.2"/>')
    # Sweep: a 40 degree wedge trailing its leading edge, turning clockwise from 3 o'clock
    trail = math.radians(-40)
    x2, y2 = CX + RADIUS * math.cos(trail), CY + RADIUS * math.sin(trail)
    out.append(
        f"<g>"
        f'<path d="M{CX} {CY}L{x2:.1f} {y2:.1f}A{RADIUS} {RADIUS} 0 0 1 {CX + RADIUS} {CY}Z" '
        f'fill="{theme["teal"]}" fill-opacity="0.16"/>'
        f'<line x1="{CX}" y1="{CY}" x2="{CX + RADIUS}" y2="{CY}" stroke="{theme["cyan"]}" stroke-width="1.5"'
        f"{glow(theme)}/>"
        f'<animateTransform attributeName="transform" type="rotate" from="0 {CX} {CY}" to="360 {CX} {CY}" '
        f'dur="{SWEEP}s" repeatCount="indefinite"/></g>'
    )
    return out


def blip(project: Project, ring_index: int, codes: dict, theme: dict) -> str:
    x, y, angle = blip_position(project, ring_index)
    color = theme["status"][project.meta.state or "unknown"]
    begin = SWEEP * angle / 360
    return (f'<g><animate attributeName="opacity" values="1;0.35;0.35" keyTimes="0;0.6;1" dur="{SWEEP}s" '
            f'begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f"{led(round(x, 1), round(y, 1), color, 'fixed', theme, r=4.5)}"
            f'<text x="{x + 9:.1f}" y="{y + 3.5:.1f}" font-size="9" font-weight="700" fill="{theme["text"]}" '
            f'fill-opacity="0.85">{esc(flight_code(project, codes))}</text></g>')


def traffic_row(index: int, project: Project, ring_index: int, codes: dict, theme: dict) -> str:
    top = 92 + index * 38
    cy = top + 15
    color = theme["status"][project.meta.state or "unknown"]
    return (f"<g>{fade_in(0.1 * index)}"
            f"{flap(LIST_X, top, 64, 30, theme)}"
            f'<text x="{LIST_X + 32}" y="{cy + 5}" text-anchor="middle" font-size="13" font-weight="700" '
            f'letter-spacing="1" fill="{theme["cyan"]}">{esc(flight_code(project, codes))}</text>'
            f'<text x="{LIST_X + 78}" y="{cy + 5}" font-size="14" fill="{theme["text"]}">'
            f"{esc(truncate(project.name, 24))}</text>"
            f'<text x="{LIST_X + 330}" y="{cy + 5}" font-size="13" fill="{theme["muted"]}">'
            f"{push_date(project.pushed_at)}</text>"
            f'<text x="{WIDTH - 52}" y="{cy + 5}" text-anchor="end" font-size="12" font-weight="700" '
            f'fill="{theme["teal"]}">{esc(RINGS[ring_index][1])}</text>'
            f"{led(WIDTH - 34, cy, color, 'fixed', theme, r=4.5)}</g>")


def radar_svg(projects: list[Project], config: dict, mode: str, today: date) -> str:
    """projects: the visible projects, most recently pushed first."""
    theme = config["theme"][mode]
    codes = config.get("codes", {})
    rings = {p.full_name: ring(p.pushed_at, today) for p in projects}
    in_range = sum(r <= 2 for r in rings.values())
    body = scope(theme)
    body += [blip(p, rings[p.full_name], codes, theme) for p in projects]
    body += [
        f'<text x="{LIST_X}" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>TRAFFIC</text>',
        f'<text x="{LIST_X + 2}" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">'
        f"RADAR · LAST PUSH PER PROJECT</text>",
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{in_range} IN RANGE</text>',
        f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
        f'fill="{theme["muted"]}">PUSHED WITHIN 30 DAYS</text>',
        f'<rect x="{LIST_X}" y="74" width="{WIDTH - 28 - LIST_X}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]
    body += [traffic_row(i, p, rings[p.full_name], codes, theme) for i, p in enumerate(projects[:LIST_ROWS])]
    title = f"Activity radar: {len(projects)} projects by age of their last push, {in_range} within 30 days"
    return document(WIDTH, HEIGHT, title, body, theme)
