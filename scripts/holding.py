"""Holding pattern: listed projects waiting for attention (failing CI, open issues, open pull requests).

A half-width panel: one row per waiting project, most urgent first, or an all-clear message.
"""

from __future__ import annotations

from projects import Project, flight_code
from svg import document, esc, fade_in, flap, heading, led, pill, truncate

WIDTH, HEIGHT = 470, 300
ROWS = 6
FAILED = ("FAILURE", "ERROR")


def waiting(projects: list[Project]) -> list[Project]:
    """Projects with a failing CI, open issues or open pull requests: failing CI first, then by open items."""
    found = [p for p in projects if p.ci in FAILED or p.open_issues or p.open_prs]
    found.sort(key=lambda p: p.name.lower())
    found.sort(key=lambda p: (p.ci not in FAILED, -(p.open_issues + p.open_prs)))
    return found


def tags(project: Project, theme: dict) -> list[tuple[str, str]]:
    out = []
    if project.ci in FAILED:
        out.append(("CI FAILED", theme["status"]["deprecated"]))
    if project.open_prs:
        out.append((f"{project.open_prs} PR{'' if project.open_prs == 1 else 'S'}", theme["cyan"]))
    if project.open_issues:
        out.append((f"{project.open_issues} ISSUE{'' if project.open_issues == 1 else 'S'}", theme["orange"]))
    return out


def row(index: int, project: Project, codes: dict, theme: dict) -> str:
    top = 88 + index * 34
    cy = top + 13
    urgent = project.ci in FAILED
    out = [f"<g>{fade_in(0.1 * index, 0.3)}", flap(24, top, 56, 26, theme),
           f'<text x="52" y="{cy + 4.5}" text-anchor="middle" font-size="12" font-weight="700" letter-spacing="1" '
           f'fill="{theme["cyan"]}">{esc(flight_code(project, codes))}</text>',
           led(94, cy, theme["status"]["deprecated"] if urgent else theme["orange"], "fast" if urgent else "slow",
               theme, r=4),
           f'<text x="106" y="{cy + 4.5}" font-size="13" fill="{theme["text"]}">{esc(truncate(project.name, 18))}'
           f"</text>"]
    x = WIDTH - 24
    for label, color in reversed(tags(project, theme)):
        width = len(label) * 5.4 + 14
        x -= width
        svg, _ = pill(x, cy, label, color, theme, 9)
        out.append(svg)
        x -= 6
    out.append("</g>")
    return "".join(out)


def holding_svg(projects: list[Project], config: dict, mode: str) -> str:
    """projects: the listed projects."""
    theme = config["theme"][mode]
    queue = waiting(projects)
    failing = sum(p.ci in FAILED for p in queue)
    count = f"{len(queue)} HOLDING" if queue else "ALL CLEAR"
    body = heading(WIDTH, "HOLDING", "CI · ISSUES · PULL REQUESTS", count,
                   f"{failing} CI FAILING", theme, compact=True)
    if queue:
        body += [row(i, p, config.get("codes", {}), theme) for i, p in enumerate(queue[:ROWS])]
        if len(queue) > ROWS:
            body.append(f'<text x="24" y="{HEIGHT - 14}" font-size="10" letter-spacing="2" '
                        f'fill="{theme["muted"]}">+{len(queue) - ROWS} MORE IN THE PATTERN</text>')
    else:
        body.append(led(WIDTH / 2, 170, theme["status"]["stable"], "pulse", theme, r=7))
        body.append(f'<text x="{WIDTH / 2}" y="206" text-anchor="middle" font-size="12" letter-spacing="3" '
                    f'fill="{theme["muted"]}">NO TRAFFIC HOLDING</text>')
    title = (f"Holding pattern: {len(queue)} projects waiting, {failing} with failing CI"
             if queue else "Holding pattern: all clear")
    return document(WIDTH, HEIGHT, title, body, theme, radius=12)
