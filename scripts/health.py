"""Fleet health: how the listed projects are doing (STATUS) and how every repository follows the standards.

A half-width panel: one stacked bar of the STATUS values of the listed projects, then one gauge per
standard file over every fetched repository, listed or not.
"""

from __future__ import annotations

from projects import REMARKS, Project
from svg import document, esc, fade_in, heading, text_width

WIDTH, HEIGHT = 470, 300
LEFT, RIGHT = 24, 446
STANDARDS = (("VERSION", "has_version"), ("STATUS", "has_status"), ("BADGES", "has_badges"),
             ("DEPENDS", "has_depends"))


def status_counts(projects: list[Project]) -> list[tuple[str, int]]:
    """(STATUS value, listed projects), in the order of the board legend; empty states are left out."""
    counts = [(state, sum(p.meta.state == state for p in projects)) for state in REMARKS if state is not None]
    return [(state, count) for state, count in counts if count]


def status_bar(projects: list[Project], theme: dict) -> list[str]:
    counts = status_counts(projects)
    total = sum(count for _, count in counts) or 1
    out = [f'<text x="{LEFT}" y="94" font-size="10" letter-spacing="2" fill="{theme["muted"]}">STATUS</text>',
           f'<rect x="{LEFT}" y="102" width="{RIGHT - LEFT}" height="14" rx="4" fill="{theme["tile"]}"/>']
    x = float(LEFT)
    for index, (state, count) in enumerate(counts):
        width = (RIGHT - LEFT) * count / total
        out.append(f'<g>{fade_in(0.1 * index, 0.3)}<rect x="{x:.1f}" y="102" width="{max(width - 2, 2):.1f}" '
                   f'height="14" rx="3" fill="{theme["status"][state]}"/></g>')
        x += width
    x, y = float(LEFT), 136
    for state, count in counts:
        label = f"{state.upper()} {count}"
        width = 14 + text_width(label, 10) + 14
        if x + width > RIGHT:
            x, y = float(LEFT), y + 18
        color = theme["status"][state]
        out.append(f'<circle cx="{x + 4:.1f}" cy="{y - 3.5}" r="4" fill="{color}"/>'
                   f'<text x="{x + 14:.1f}" y="{y}" font-size="10" font-weight="700" fill="{color}">'
                   f"{esc(label)}</text>")
        x += width
    return out


def gauges(projects: list[Project], theme: dict) -> list[str]:
    total = len(projects) or 1
    out = [f'<text x="{LEFT}" y="186" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
           f"STANDARD FILES · ALL REPOSITORIES</text>"]
    for index, (name, attribute) in enumerate(STANDARDS):
        y = 200 + index * 22
        count = sum(getattr(p.meta, attribute) for p in projects)
        ratio = count / total
        color = theme["status"]["stable"] if ratio == 1 else theme["teal"] if ratio >= 0.5 else theme["orange"]
        out.append(f'<g>{fade_in(0.4 + 0.1 * index, 0.3)}'
                   f'<text x="{LEFT}" y="{y + 10}" font-size="11" font-weight="700" fill="{theme["text"]}">'
                   f"{name}</text>"
                   f'<rect x="104" y="{y}" width="270" height="12" rx="4" fill="{theme["tile"]}"/>'
                   f'<rect x="104" y="{y}" width="{max(270 * ratio, 2):.1f}" height="12" rx="4" fill="{color}"/>'
                   f'<text x="{RIGHT}" y="{y + 10}" text-anchor="end" font-size="11" fill="{theme["muted"]}">'
                   f"{count}/{len(projects)}</text></g>")
    return out


def health_svg(projects: list[Project], warnings: int, config: dict, mode: str) -> str | None:
    """projects: every fetched repository; warnings: repositories the lint report flags."""
    if not projects:
        return None
    theme = config["theme"][mode]
    listed = [p for p in projects if p.visible]
    note = "NO LINT WARNING" if not warnings else f"{warnings} WITH LINT WARNINGS"
    body = heading(WIDTH, "FLEET HEALTH", "STATUS · STANDARDS", f"{len(listed)}/{len(projects)} LISTED", note,
                   theme, compact=True)
    body += status_bar(listed, theme)
    body += gauges(projects, theme)
    complete = sum(all(getattr(p.meta, a) for _, a in STANDARDS) for p in projects)
    title = (f"Fleet health: {len(listed)} of {len(projects)} repositories listed, "
             f"{complete} carry all four standard files, {warnings} with lint warnings")
    return document(WIDTH, HEIGHT, title, body, theme, radius=12)
