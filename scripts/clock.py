"""Shift clock: when the commits of the last year were written, by weekday and hour.

A half-width panel: a 7 x 24 heatmap (Monday on top) in the configured timezone, then the peak
hour, the busiest weekday and the share of night commits.
"""

from __future__ import annotations

from svg import document, fade_in, glow, heading, stat_tile

WIDTH, HEIGHT = 470, 300
GRID_X, GRID_Y = 62, 104
CELL, GAP = 13, 3
PITCH = CELL + GAP
DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
NIGHT = (22, 23, 0, 1, 2, 3, 4, 5)
OPACITY = (0, 0.3, 0.55, 0.8, 1)


def monday_first(grid: list[list[int]]) -> list[list[int]]:
    """data.json keeps Sunday first, like the contribution calendar."""
    return grid[1:] + grid[:1]


def level(value: int, peak: int) -> int:
    if not value or not peak:
        return 0
    return min(4, 1 + int(4 * value / (peak + 1)))


def clock_svg(clock: dict | None, config: dict, mode: str) -> str | None:
    """clock: the "clock" entry of data.json; None when there is no commit to draw."""
    if not clock or not clock.get("commits"):
        return None
    theme = config["theme"][mode]
    grid = monday_first(clock["grid"])
    peak = max(max(row) for row in grid)
    hours = [sum(row[h] for row in grid) for h in range(24)]
    days = [sum(row) for row in grid]
    total = sum(days)
    night = sum(hours[h] for h in NIGHT)
    body = heading(WIDTH, "SHIFT CLOCK", "COMMITS BY WEEKDAY AND HOUR", f"{clock['commits']} COMMITS",
                   str(clock.get("timezone", "UTC")).upper(), theme, compact=True)
    for hour in range(0, 24, 3):
        body.append(f'<text x="{GRID_X + hour * PITCH}" y="{GRID_Y - 8}" font-size="9" fill="{theme["muted"]}">'
                    f"{hour:02d}</text>")
    for index, (name, row) in enumerate(zip(DAYS, grid)):
        y = GRID_Y + index * PITCH
        cells = []
        for hour, value in enumerate(row):
            x = GRID_X + hour * PITCH
            tip = f"<title>{value} commit{'' if value == 1 else 's'} on {name} at {hour:02d}:00</title>"
            step = level(value, peak)
            if step == 0:
                cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{theme["tile"]}" '
                             f'stroke="{theme["grid"]}" stroke-opacity="0.6">{tip}</rect>')
            else:
                color = theme["cyan"] if step == 4 else theme["teal"]
                cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{color}" '
                             f'fill-opacity="{OPACITY[step]}"{glow(theme) if step == 4 else ""}>{tip}</rect>')
        body.append(f'<text x="{GRID_X - 10}" y="{y + 10}" text-anchor="end" font-size="9" letter-spacing="1" '
                    f'fill="{theme["muted"]}">{name}</text>')
        body.append(f"<g>{fade_in(0.08 * index, 0.3)}{''.join(cells)}</g>")
    peak_hour = max(range(24), key=lambda h: (hours[h], -h))
    busiest = max(range(7), key=lambda d: (days[d], -d))
    x = 24.0
    for label, value in (("PEAK", f"{peak_hour:02d}H"), ("BUSIEST", DAYS[busiest]),
                         ("NIGHT", f"{round(100 * night / total) if total else 0}%")):
        svg, width = stat_tile(x, HEIGHT - 50, label, value, theme)
        body.append(svg)
        x += width + 18
    title = (f"Shift clock: {clock['commits']} commits, peak at {peak_hour:02d}:00, busiest on {DAYS[busiest]}, "
             f"{clock.get('timezone', 'UTC')} time")
    return document(WIDTH, HEIGHT, title, body, theme, radius=12)
