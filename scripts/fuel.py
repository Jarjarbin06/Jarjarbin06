"""Fuel mix: the code of the listed projects by language, from GitHub's byte counts.

A half-width panel: one stacked bar of the main languages, then a legend with their share.
"""

from __future__ import annotations

from projects import Project
from svg import document, esc, fade_in, heading, readable, truncate

WIDTH, HEIGHT = 470, 300
LEFT, RIGHT = 24, 446
SHOWN = 7  # Languages with their own segment; the rest is grouped as OTHER


def language_totals(projects: list[Project]) -> list[tuple[str, str | None, int]]:
    """(language, color, bytes), biggest first (ties by name), over the given projects."""
    totals: dict[str, list] = {}
    for project in projects:
        for name, color, size in project.languages:
            entry = totals.setdefault(name, [color, 0])
            entry[1] += size
    ordered = sorted(totals.items(), key=lambda item: (-item[1][1], item[0].lower()))
    return [(name, color, size) for name, (color, size) in ordered]


def size_label(size: int) -> str:
    for unit, step in (("MB", 1 << 20), ("KB", 1 << 10)):
        if size >= step:
            return f"{size / step:.1f} {unit}"
    return f"{size} B"


def fuel_svg(projects: list[Project], config: dict, mode: str) -> str | None:
    """projects: the listed projects; None when GitHub reported no language for any of them."""
    totals = language_totals(projects)
    if not totals:
        return None
    theme = config["theme"][mode]
    grand = sum(size for _, _, size in totals)
    shown = totals[:SHOWN]
    rest = sum(size for _, _, size in totals[SHOWN:])
    if rest:
        shown.append(("Other", None, rest))
    primary = sum(1 for p in projects if p.language == totals[0][0])
    body = heading(WIDTH, "FUEL MIX", "CODE BY LANGUAGE · LISTED PROJECTS", f"{len(totals)} LANGUAGES",
                   size_label(grand), theme, compact=True)
    body.append(f'<rect x="{LEFT}" y="92" width="{RIGHT - LEFT}" height="18" rx="5" fill="{theme["tile"]}"/>')
    x = float(LEFT)
    colors = []
    for index, (name, color, size) in enumerate(shown):
        tone = readable(color, theme, 2.0) if color else theme["muted"]
        colors.append(tone)
        width = (RIGHT - LEFT) * size / grand
        body.append(f'<g>{fade_in(0.08 * index, 0.3)}<rect x="{x:.1f}" y="92" width="{max(width - 2, 2):.1f}" '
                    f'height="18" rx="4" fill="{tone}"/></g>')
        x += width
    for index, ((name, _, size), tone) in enumerate(zip(shown, colors)):
        col, row = index % 2, index // 2
        lx, ly = LEFT + col * 214, 140 + row * 30
        share = 100 * size / grand
        body.append(f'<g>{fade_in(0.4 + 0.06 * index, 0.3)}'
                    f'<rect x="{lx}" y="{ly - 10}" width="12" height="12" rx="3" fill="{tone}"/>'
                    f'<text x="{lx + 20}" y="{ly}" font-size="12" font-weight="700" fill="{theme["text"]}">'
                    f"{esc(truncate(name, 12))}</text>"
                    f'<text x="{lx + 196}" y="{ly}" text-anchor="end" font-size="12" fill="{theme["cyan"]}">'
                    f"{share:.1f}%</text></g>")
    body.append(f'<text x="{LEFT}" y="{HEIGHT - 22}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
                f"PRIMARY LANGUAGE OF {primary}/{len(projects)} PROJECTS: {esc(totals[0][0].upper())}</text>")
    title = "Fuel mix: " + ", ".join(f"{name} {100 * size / grand:.0f}%" for name, _, size in shown)
    return document(WIDTH, HEIGHT, title, body, theme, radius=12)
