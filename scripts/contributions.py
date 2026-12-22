"""Contribution log: the GitHub contribution calendar of the last year, drawn in the profile style.

One column per week (Sunday on top), one cell per day, its intensity given by GitHub's quartile
level. The columns light up from left to right, and the stats line reads the streaks off the days.
"""

from __future__ import annotations

from datetime import date

from svg import bars, document, fade_in, glow, heading, stat_tile

WIDTH, HEIGHT = 960, 430
GRID_X, GRID_Y = 72, 118  # Top-left corner of the first cell
CELL, GAP = 13, 3
PITCH = CELL + GAP
OPACITY = (0, 0.3, 0.55, 0.8, 1)  # Fill opacity of the teal cells, by level
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
DAY_LABELS = {1: "MON", 3: "WED", 5: "FRI"}
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
EXTRAS_Y, EXTRAS_H = 274, 64  # Top and height of the monthly and weekday bars


def parse(data: dict) -> list[tuple[date, int, int]]:
    """(day, count, level 0-4) for every day of the calendar, oldest first."""
    return [(date.fromisoformat(day), int(count), max(0, min(4, int(level))))
            for day, count, level in data.get("days", [])]


def streaks(days: list[tuple[date, int, int]]) -> tuple[int, int]:
    """(longest, current) runs of days with at least one contribution.

    The current run may skip the last day: a day without contributions yet does not break it.
    """
    longest = run = 0
    for _, count, _ in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    counts = [count for _, count, _ in days]
    if counts and not counts[-1]:
        counts.pop()
    current = 0
    for count in reversed(counts):
        if not count:
            break
        current += 1
    return longest, current


def weeks_of(days: list[tuple[date, int, int]]) -> list[list[tuple[date, int, int]]]:
    """Split the days into Sunday-first weeks; the first and last weeks may be partial."""
    weeks: list[list[tuple[date, int, int]]] = []
    for day in days:
        if not weeks or day[0].isoweekday() % 7 == 0:
            weeks.append([])
        weeks[-1].append(day)
    return weeks


def cell(x: float, y: float, level: int, theme: dict, day: date | None = None, count: int = 0) -> str:
    """One day; with a day, it carries a tooltip."""
    tip = ""
    if day is not None:
        tip = f"<title>{count} contribution{'' if count == 1 else 's'} on {day.isoformat()}</title>"
    if level == 0:
        return (f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{theme["tile"]}" '
                f'stroke="{theme["grid"]}" stroke-opacity="0.6">{tip}</rect>')
    color = theme["cyan"] if level == 4 else theme["teal"]
    halo = glow(theme) if level == 4 else ""
    return (f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{color}" '
            f'fill-opacity="{OPACITY[level]}"{halo}>{tip}</rect>')


def month_labels(weeks: list[list[tuple[date, int, int]]]) -> dict[int, str]:
    """Week index -> month name, on the first week of each month, when the previous label leaves room."""
    months = [week[0][0].month for week in weeks]
    starts = [i for i in range(len(months)) if i == 0 or months[i] != months[i - 1]]
    labels: dict[int, str] = {}
    for position, index in enumerate(starts):
        following = starts[position + 1] if position + 1 < len(starts) else len(months)
        if following - index < 3 and index == 0:
            continue  # A partial first month would collide with the next label
        if labels and index - max(labels) < 3:
            continue
        labels[index] = MONTHS[months[index] - 1]
    return labels


def grid(weeks: list[list[tuple[date, int, int]]], theme: dict) -> list[str]:
    out = []
    for index, label in month_labels(weeks).items():
        out.append(f'<text x="{GRID_X + index * PITCH}" y="{GRID_Y - 10}" font-size="10" letter-spacing="1" '
                   f'fill="{theme["muted"]}">{label}</text>')
    for index, week in enumerate(weeks):
        x = GRID_X + index * PITCH
        cells = [cell(x, GRID_Y + (d.isoweekday() % 7) * PITCH, level, theme, d, count) for d, count, level in week]
        out.append(f"<g>{fade_in(0.015 * index, 0.3)}{''.join(cells)}</g>")
    for row, label in DAY_LABELS.items():
        out.append(f'<text x="{GRID_X - 10}" y="{GRID_Y + row * PITCH + 10}" text-anchor="end" font-size="9" '
                   f'letter-spacing="1" fill="{theme["muted"]}">{label}</text>')
    return out


def legend(theme: dict) -> list[str]:
    right = WIDTH - 28
    x = right - 5 * PITCH - 34
    out = [f'<text x="{x - 8}" y="{HEIGHT - 31}" text-anchor="end" font-size="10" letter-spacing="2" '
           f'fill="{theme["muted"]}">LESS</text>']
    for level in range(5):
        out.append(cell(x + level * PITCH, HEIGHT - 42, level, theme))
    out.append(f'<text x="{right}" y="{HEIGHT - 31}" text-anchor="end" font-size="10" letter-spacing="2" '
               f'fill="{theme["muted"]}">MORE</text>')
    return out


def monthly(days: list[tuple[date, int, int]]) -> list[tuple[str, int]]:
    """(month name, contributions) for every calendar month the days touch, oldest first."""
    totals: dict[tuple[int, int], int] = {}
    for day, count, _ in days:
        key = (day.year, day.month)
        totals[key] = totals.get(key, 0) + count
    return [(MONTHS[month - 1], total) for (_, month), total in totals.items()]


def weekdays(days: list[tuple[date, int, int]]) -> list[int]:
    """Contributions per weekday, Monday first."""
    totals = [0] * 7
    for day, count, _ in days:
        totals[day.weekday()] += count
    return totals


def extras(days: list[tuple[date, int, int]], theme: dict) -> list[str]:
    months = monthly(days)
    split = weekdays(days)
    out = [f'<text x="28" y="{EXTRAS_Y - 18}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
           f"PER MONTH</text>",
           f'<text x="660" y="{EXTRAS_Y - 18}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
           f"PER WEEKDAY</text>"]
    out += bars([total for _, total in months], [name for name, _ in months], 28, EXTRAS_Y, 600, EXTRAS_H, theme,
                delay=0.8)
    out += bars(split, list(WEEKDAYS), 660, EXTRAS_Y, WIDTH - 28 - 660, EXTRAS_H, theme, delay=1.2)
    return out


def contributions_svg(data: dict | None, config: dict, mode: str) -> str | None:
    """data: the "contributions" entry of data.json; None when there is no calendar to draw."""
    days = parse(data or {})
    if not days:
        return None
    theme = config["theme"][mode]
    total = int(data.get("total", sum(count for _, count, _ in days)))
    weeks = weeks_of(days)[-53:]
    longest, current = streaks(days)
    active = sum(1 for _, count, _ in days if count)
    best_day, best = max(((d, count) for d, count, _ in days), key=lambda item: item[1])

    body = heading(WIDTH, "LOGBOOK", "CONTRIBUTIONS · LAST 12 MONTHS", f"{total} CONTRIBUTIONS",
                   f"{days[0][0].isoformat()} → {days[-1][0].isoformat()}", theme)
    body += grid(weeks, theme)
    body += extras(days, theme)
    y = HEIGHT - 48
    x = 28.0
    for label, value in (("ACTIVE DAYS", str(active)), ("BEST STREAK", f"{longest}D"),
                         ("CURRENT", f"{current}D"), (f"BEST DAY · {best_day.isoformat()}", str(best))):
        svg, width = stat_tile(x, y, label, value, theme)
        body.append(svg)
        x += width + 24
    body += legend(theme)
    title = (f"Contribution logbook: {total} contributions in the last year, {active} active days, "
             f"best streak {longest} days, current streak {current} days")
    return document(WIDTH, HEIGHT, title, body, theme)
