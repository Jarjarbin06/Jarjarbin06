"""Flight plan: the releases of the last month on a timeline, then every release in a full log.

Releases come from GitHub releases, or tags for a repository without any. The top section draws
one lane per repository that released within the last WINDOW days; the bottom section lists
every release of every repository, grouped by repository. The latest release of the profile
glows in pink, the latest of each repository is outlined.
"""

from __future__ import annotations

from datetime import date, timedelta

from projects import MONTHS, Project, flight_code, push_date
from svg import document, esc, fade_in, flap, glow, heading, truncate, version_tiles

WIDTH = 960
AXIS_X0, AXIS_X1 = 256, 924
TOP, LANE = 116, 58
WINDOW = 30  # Days shown on the timeline
TAG_SIZE = 9
TAG_CHAR = TAG_SIZE * 0.6
ABOVE, BELOW = -12, 21  # Label baselines around the lane: above first, below when above is taken
LOG_COLS, CHIP_H, CHIP_GAP = 5, 24, 8


Release = tuple[str, date]


def release_lanes(projects: list[Project], today: date) -> list[tuple[Project, list[Release]]]:
    """(project, [(tag, day), ...] oldest first) for every project with a release, latest release first."""
    out = []
    for project in projects:
        found = sorted(((tag, date.fromisoformat(when)) for tag, when in project.releases), key=lambda r: (r[1], r[0]))
        found = [(tag, day) for tag, day in found if day <= today]
        if found:
            out.append((project, found))
    out.sort(key=lambda item: item[0].name.lower())
    out.sort(key=lambda item: item[1][-1][1], reverse=True)
    return out


def recent(found: list[tuple[Project, list[Release]]], today: date) -> list[tuple[Project, list[Release]]]:
    """The lanes of the timeline: each repository with its releases of the last WINDOW days."""
    start = today - timedelta(days=WINDOW)
    out = [(project, [r for r in releases if r[1] >= start]) for project, releases in found]
    return [(project, releases) for project, releases in out if releases]


def x_of(day: date, today: date, span: int) -> float:
    return AXIS_X0 + (AXIS_X1 - AXIS_X0) * (span - (today - day).days) / span


def ticks(today: date, span: int) -> list[tuple[date, str]]:
    """Mondays on a short axis; otherwise month starts, every N months so that ticks stay 48 px apart."""
    if span <= 70:
        day = today - timedelta(days=today.weekday())
        out = []
        while (today - day).days <= span:
            out.append((day, f"{day.day:02d} {MONTHS[day.month - 1]}"))
            day -= timedelta(days=7)
        return out
    per_month = (AXIS_X1 - AXIS_X0) * 30.4 / span
    step = next(s for s in (1, 2, 3, 6, 12, 24) if s * per_month >= 48)
    out = []
    month = date(today.year, today.month, 1)
    while (today - month).days <= span:
        if (month.month - 1) % step == 0:
            label = f"{MONTHS[month.month - 1]} {month.year % 100:02d}" if month.month == 1 or step >= 12 \
                else MONTHS[month.month - 1]
            out.append((month, label))
        month = (month - timedelta(days=1)).replace(day=1)
    return out


def version_key(tag: str) -> tuple[int, ...]:
    """v3.8.0 -> (3, 8, 0); anything that is not a number counts as 0."""
    parts = []
    for part in tag.lstrip("vV").split("."):
        digits = "".join(c for c in part if c.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def label_order(releases: list[Release]) -> list[int]:
    """Indexes of the releases in the order their labels claim room: latest, first, then each new
    major or minor version (newest first), then the patches (newest first)."""
    latest, first = len(releases) - 1, 0
    bumps, patches = [], []
    for index in range(len(releases) - 1, 0, -1):
        previous, current = version_key(releases[index - 1][0]), version_key(releases[index][0])
        (bumps if current[:2] != previous[:2] else patches).append(index)
    order = [latest, first, *bumps, *patches]
    return list(dict.fromkeys(order))


def place_labels(releases: list[Release], today: date, span: int) -> dict[int, tuple[float, int]]:
    """index -> (label center x, baseline offset); a label that fits neither above nor below is left out."""
    taken: dict[int, list[tuple[float, float]]] = {ABOVE: [], BELOW: []}
    placed = {}
    for index in label_order(releases):
        tag = truncate(releases[index][0], 10)
        half = len(tag) * TAG_CHAR / 2 + 3
        x = x_of(releases[index][1], today, span)
        x = min(max(x, AXIS_X0 + half), WIDTH - 12 - half)  # Keep the label inside the panel
        for tier in (ABOVE, BELOW):
            if all(x + half <= left or x - half >= right for left, right in taken[tier]):
                taken[tier].append((x - half, x + half))
                placed[index] = (x, tier)
                break
    return placed


def axis(today: date, span: int, bottom: float, theme: dict) -> list[str]:
    out = []
    for day, label in ticks(today, span):
        x = x_of(day, today, span)
        if AXIS_X0 <= x <= AXIS_X1 - 36:
            out.append(f'<line x1="{x:.1f}" y1="{TOP - 10}" x2="{x:.1f}" y2="{bottom}" stroke="{theme["grid"]}" '
                       f'stroke-dasharray="2 4"/>')
            out.append(f'<text x="{x + 4:.1f}" y="{TOP - 14}" font-size="9" letter-spacing="1" '
                       f'fill="{theme["muted"]}">{label}</text>')
    out.append(f'<line x1="{AXIS_X1}" y1="{TOP - 24}" x2="{AXIS_X1}" y2="{bottom}" stroke="{theme["orange"]}" '
               f'stroke-dasharray="3 3"/>')
    out.append(f'<text x="{AXIS_X1 - 4}" y="{TOP - 28}" text-anchor="end" font-size="9" font-weight="700" '
               f'letter-spacing="2" fill="{theme["orange"]}">NOW</text>')
    return out


def code_tile(x: float, cy: float, project: Project, codes: dict, theme: dict) -> str:
    return (flap(x, cy - 13, 56, 26, theme)
            + f'<text x="{x + 28}" y="{cy + 4.5}" text-anchor="middle" font-size="12" font-weight="700" '
              f'letter-spacing="1" fill="{theme["cyan"]}">{esc(flight_code(project, codes))}</text>')


def lane(index: int, project: Project, releases: list[Release], latest: date, codes: dict, today: date, span: int,
         theme: dict) -> str:
    cy = TOP + index * LANE + LANE / 2
    first_x = x_of(releases[0][1], today, span)
    out = [f"<g>{fade_in(0.12 * index, 0.4)}",
           code_tile(28, cy, project, codes, theme),
           f'<text x="96" y="{cy + 4.5}" font-size="13" fill="{theme["text"]}">{esc(truncate(project.name, 19))}'
           f"</text>",
           f'<line x1="{AXIS_X0}" y1="{cy}" x2="{AXIS_X1}" y2="{cy}" stroke="{theme["teal"]}" stroke-opacity="0.2"/>',
           f'<line x1="{first_x:.1f}" y1="{cy}" x2="{AXIS_X1}" y2="{cy}" stroke="{theme["teal"]}" stroke-width="2" '
           f'stroke-opacity="0.6"/>']
    labels = place_labels(releases, today, span)
    for position, (tag, day) in enumerate(releases):
        x = x_of(day, today, span)
        hot = day == latest and position == len(releases) - 1
        color = theme["pink"] if hot else theme["cyan"]
        out.append(f'<rect x="{x - 4:.1f}" y="{cy - 4}" width="8" height="8" fill="{color}" '
                   f'stroke="{theme["bg"]}" stroke-width="1" transform="rotate(45 {x:.1f} {cy})"'
                   f'{glow(theme) if hot else ""}><title>{esc(project.name)} {esc(tag)} on {day.isoformat()}</title>'
                   f"</rect>")
        if position in labels:
            lx, tier = labels[position]
            out.append(f'<text x="{lx:.1f}" y="{cy + tier}" text-anchor="middle" font-size="{TAG_SIZE}" '
                       f'font-weight="700" fill="{color}">{esc(truncate(tag, 10))}</text>')
    out.append("</g>")
    return "".join(out)


def release_log(found: list[tuple[Project, list[Release]]], top: float, latest: date, codes: dict,
                theme: dict) -> tuple[list[str], float]:
    """Every release, grouped by repository, newest first; returns the SVG and its bottom."""
    out = [f'<text x="28" y="{top}" font-size="13" font-weight="800" letter-spacing="4" fill="{theme["orange"]}"'
           f"{glow(theme)}>RELEASE LOG</text>",
           f'<text x="{WIDTH - 28}" y="{top}" text-anchor="end" font-size="10" letter-spacing="2" '
           f'fill="{theme["muted"]}">EVERY RELEASE · NEWEST FIRST</text>',
           f'<line x1="28" y1="{top + 10}" x2="{WIDTH - 28}" y2="{top + 10}" stroke="{theme["grid"]}"/>']
    y = top + 34
    for group, (project, releases) in enumerate(found):
        first, last = releases[0][1], releases[-1][1]
        out.append(f"<g>{fade_in(0.6 + 0.15 * group, 0.4)}"
                   + code_tile(28, y, project, codes, theme)
                   + f'<text x="96" y="{y + 5}" font-size="14" font-weight="700" fill="{theme["text"]}">'
                     f"{esc(project.name)}</text>"
                   + f'<text x="{WIDTH - 28}" y="{y + 5}" text-anchor="end" font-size="10" letter-spacing="2" '
                     f'fill="{theme["muted"]}">{len(releases)} RELEASE{"" if len(releases) == 1 else "S"} · '
                     f"{push_date(first.isoformat())} → {push_date(last.isoformat())}</text>")
        y += 24
        tiles = [(tag, push_date(day.isoformat()),
                  theme["pink"] if position == 0 and day == latest else theme["cyan"], position == 0)
                 for position, (tag, day) in enumerate(reversed(releases))]
        svg, used = version_tiles(tiles, 28, y, WIDTH - 56, theme, LOG_COLS, CHIP_H, CHIP_GAP)
        out += svg
        y += used + 32
        out.append("</g>")
    return out, y - 20


def flightplan_svg(projects: list[Project], config: dict, mode: str, today: date) -> str | None:
    """projects: every fetched repository; None when none of them has a release."""
    found = release_lanes(projects, today)
    if not found:
        return None
    theme = config["theme"][mode]
    codes = config.get("codes", {})
    count = sum(len(releases) for _, releases in found)
    latest_tag, latest = max(((tag, day) for _, releases in found for tag, day in releases),
                             key=lambda r: (r[1], version_key(r[0])))
    lanes = recent(found, today)
    in_window = sum(len(releases) for _, releases in lanes)
    bottom = TOP + LANE * max(len(lanes), 1)
    body = heading(WIDTH, "FLIGHT PLAN", f"RELEASES · LAST {WINDOW} DAYS: {in_window}", f"{count} RELEASES",
                   f"LATEST {latest_tag} · {latest.isoformat()}", theme)
    body += axis(today, WINDOW, bottom, theme)
    if lanes:
        body += [lane(i, p, releases, latest, codes, today, WINDOW, theme) for i, (p, releases) in enumerate(lanes)]
    else:
        body.append(f'<text x="{(AXIS_X0 + AXIS_X1) / 2}" y="{TOP + LANE / 2 + 4}" text-anchor="middle" '
                    f'font-size="11" letter-spacing="3" fill="{theme["muted"]}">NO RELEASE IN THE LAST {WINDOW} DAYS'
                    f"</text>")
    log, end = release_log(found, bottom + 44, latest, codes, theme)
    body += log
    title = (f"Flight plan: {in_window} releases in the last {WINDOW} days, {count} releases of {len(found)} "
             f"repositor{'y' if len(found) == 1 else 'ies'} since {releases_start(found)}, latest {latest_tag}")
    return document(WIDTH, int(end + 20), title, body, theme)


def releases_start(found: list[tuple[Project, list[Release]]]) -> str:
    return min(day for _, releases in found for _, day in releases).isoformat()
