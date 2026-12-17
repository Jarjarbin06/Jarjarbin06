"""Personal dashboard (EXTRA.md): SVG panels drawn from extra.toml.

Same control-room style as the main profile, with the palette of the profile picture:
its orange as primary color and the robe blue as secondary ([theme] in extra.toml).
"""

from __future__ import annotations

from banner import emblem
from briefing import PLANE
from markup import picture
from strips import link_svg, section_svg
from svg import SANS_RATIO, document, esc, fade_in, flap, glow, led, pill, text_width, truncate, wrap

WIDTH, HEAD = 960, 78
RIGHT = WIDTH - 24
MODES = ("dark", "light")

# status -> (default label, theme status color, LED behavior)
DUTY = {
    "active": ("Active", "stable", "fixed"),
    "occasional": ("Occasional", "development", "slow"),
    "paused": ("Paused", "WIP", "dim"),
    "archived": ("Archived", "archived", "off"),
}
LEGEND = (("active", "Active"), ("occasional", "Occasional / in progress"), ("paused", "Paused"),
          ("archived", "Abandoned / archived"))


def extra_theme(profile: dict, extra: dict, mode: str) -> dict:
    """The main profile theme with the colors extra.toml overrides."""
    theme = dict(profile["theme"][mode])
    theme.update(extra.get("theme", {}).get(mode, {}))
    return theme


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def head(title: str, subtitle: str, theme: dict, right: str = "", right_sub: str = "") -> list[str]:
    return [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(title.upper())}</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">{esc(subtitle.upper())}</text>',
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{esc(right.upper())}</text>',
        f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
        f'fill="{theme["muted"]}">{esc(right_sub.upper())}</text>',
        f'<rect x="24" y="74" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]


def sub(y: float, label: str, theme: dict, x: float = 24, width: float = WIDTH - 48) -> str:
    """Small group label with a hairline."""
    return (f'<text x="{x}" y="{y}" font-size="10" font-weight="700" letter-spacing="2" fill="{theme["teal"]}">'
            f'{esc(label.upper())}</text>'
            f'<line x1="{x + text_width(label, 10, spacing=2) + 10:.1f}" y1="{y - 3.5}" x2="{x + width}" y2="{y - 3.5}" '
            f'stroke="{theme["grid"]}"/>')


def status_mark(right: float, cy: float, item: dict, theme: dict) -> str:
    """LED and label, right-aligned; `label` in the item overrides the default text."""
    default, key, behavior = DUTY.get(item.get("status", "active"), DUTY["active"])
    label = item.get("label", default).upper()
    color = theme["status"][key]
    x = right - text_width(label, 10, spacing=1)
    return (led(round(x - 11, 1), cy, color, behavior, theme, r=4) +
            f'<text x="{right}" y="{cy + 3.5}" text-anchor="end" font-size="10" font-weight="700" letter-spacing="1" '
            f'fill="{color}">{esc(label)}</text>')


def gauge(x: float, cy: float, score: float, theme: dict, width: float = 180, segments: int = 4) -> str:
    """Segmented level bar; each segment fills with the part of the score it covers."""
    gap = 5
    size = (width - gap * (segments - 1)) / segments
    out = []
    for i in range(segments):
        sx = x + i * (size + gap)
        fill = min(max(score - i, 0), 1)
        out.append(f'<rect x="{sx:.1f}" y="{cy - 5}" width="{size:.1f}" height="10" rx="2" fill="{theme["tile"]}"/>')
        if fill:
            out.append(f'<rect x="{sx:.1f}" y="{cy - 5}" width="{size * fill:.1f}" height="10" rx="2" '
                       f'fill="{theme["orange"]}"/>')
    return "".join(out)


def sans(x: float, y: float, text: str, theme: dict, size: float = 13, color: str = "text", anchor: str = "") -> str:
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text class="sans" x="{x:.1f}" y="{y:.1f}" font-size="{size}"{a} fill="{theme[color]}">{esc(text)}</text>'


def bold(x: float, y: float, text: str, theme: dict, size: float = 14, color: str = "text") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="700" fill="{theme[color]}">{esc(text)}</text>'


def fits(text: str, width: float, size: float, ratio: float = SANS_RATIO) -> str:
    return truncate(text, max(4, int(width / (size * ratio))))


def tiles(y: float, items: list[tuple[str, str]], theme: dict, height: float = 76) -> list[str]:
    """Row of equal tiles: a title with an orange marker, and two lines of text."""
    count = max(len(items), 1)
    width = (WIDTH - 48 - 12 * (count - 1)) / count
    out = []
    for index, (title, text) in enumerate(items):
        x = 24 + index * (width + 12)
        out.append(f"<g>{fade_in(0.08 * index)}"
                   f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="{height}" rx="6" fill="{theme["tile"]}"/>'
                   f'<rect x="{x:.1f}" y="{y + 12}" width="3" height="18" rx="1.5" fill="{theme["orange"]}"/>'
                   + bold(x + 14, y + 26, fits(title.upper(), width - 28, 13, 0.6), theme, 13))
        for line_index, line in enumerate(wrap(text, width - 28, 12, SANS_RATIO, 2)):
            out.append(sans(x + 14, y + 48 + line_index * 16, line, theme, 12, "muted"))
        out.append("</g>")
    return out


# ---------------------------------------------------------------------------
# Panels
# ---------------------------------------------------------------------------

def header_svg(extra: dict, theme: dict) -> str:
    page = extra["page"]
    x0 = 232
    body = [emblem(theme, True),
            f'<text x="{x0}" y="70" font-size="36" font-weight="800" letter-spacing="3" '
            f'fill="{theme["orange"]}"{glow(theme)}>{esc(page["title"].upper())}</text>',
            f'<text x="{x0 + 2}" y="96" font-size="12" letter-spacing="3" fill="{theme["teal"]}">'
            f'{esc(page["subtitle"].upper())}</text>']
    for index, line in enumerate(wrap(page.get("about", ""), WIDTH - x0 - 28, 13, SANS_RATIO, 2)):
        body.append(sans(x0 + 2, 124 + index * 18, line, theme))
    x = x0 + 2
    for status, label in LEGEND:
        _, key, behavior = DUTY[status]
        body.append(led(x + 5, 176, theme["status"][key], behavior, theme, r=4.5))
        body.append(f'<text x="{x + 16}" y="180" font-size="10" font-weight="700" letter-spacing="1" '
                    f'fill="{theme["muted"]}">{esc(label.upper())}</text>')
        x += 16 + text_width(label, 10, spacing=1) + 22
    return document(WIDTH, 208, f"{page['title']}: {page.get('about', '')}", body, theme)


def life_svg(extra: dict, theme: dict) -> str:
    life = extra["life"]
    body = head("Life", "Current situation · interests", theme)
    y = HEAD + 24
    for index, row in enumerate(life.get("situation", [])):
        body.append(f"<g>{fade_in(0.08 * index)}{flap(24, y, 120, 28, theme)}"
                    f'<text x="84" y="{y + 18}" text-anchor="middle" font-size="10" font-weight="700" '
                    f'letter-spacing="1.5" fill="{theme["cyan"]}">{esc(row["topic"].upper())}</text>'
                    + sans(160, y + 19, fits(row["text"], RIGHT - 160 - 150, 14), theme, 14)
                    + (status_mark(RIGHT, y + 14, row, theme) if "status" in row else "") + "</g>")
        y += 38
    y += 18
    body.append(sub(y, "Interests", theme))
    body += tiles(y + 14, [(i["name"], i["topics"]) for i in life.get("interests", [])], theme)
    return document(WIDTH, int(y + 14 + 76 + 22), "Life: current situation and interests", body, theme)


def goals_svg(extra: dict, theme: dict) -> str:
    goals = extra["goals"]
    columns = (("Short term", goals.get("short", [])), ("Medium term", goals.get("medium", [])),
               ("Long term", goals.get("long", [])))
    width = (WIDTH - 48 - 24) / 3
    body = head("Goals", "Flight plan · short, medium and long term", theme)
    bottom = HEAD
    for col, (title, items) in enumerate(columns):
        x = 24 + col * (width + 12)
        y = HEAD + 22
        body.append(f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="26" rx="4" fill="{theme["tile"]}"/>'
                    f'<text x="{x + 12:.1f}" y="{y + 17}" font-size="11" font-weight="700" letter-spacing="2" '
                    f'fill="{theme["orange"]}">{esc(title.upper())}</text>')
        y += 50
        first = y
        marks = []
        for index, item in enumerate(items):
            lines = wrap(item, width - 34, 13, SANS_RATIO, 3)
            marks.append(f'<circle cx="{x + 10:.1f}" cy="{y - 4}" r="4.5" fill="{theme["teal"]}"/>')
            for line_index, line in enumerate(lines):
                marks.append(sans(x + 26, y + line_index * 17, line, theme))
            last = y
            y += len(lines) * 17 + 12
        if items:
            body.append(f'<line x1="{x + 10:.1f}" y1="{first - 4}" x2="{x + 10:.1f}" y2="{last - 4}" '
                        f'stroke="{theme["teal"]}" stroke-opacity="0.4" stroke-width="2"/>')
        body.append(f"<g>{fade_in(0.15 * col)}" + "".join(marks) + "</g>")
        bottom = max(bottom, y)
    return document(WIDTH, int(bottom + 12), "Goals: short, medium and long term", body, theme)


def skills_svg(extra: dict, theme: dict) -> str:
    body = head("Skills", "Matrix · learning tracker", theme)
    y = HEAD + 30
    for title, rows in (("Skills matrix", extra.get("skills", [])), ("Learning tracker", extra.get("learning", []))):
        body.append(sub(y, title, theme))
        y += 26
        for index, row in enumerate(rows):
            body.append(f"<g>{fade_in(0.06 * index)}"
                        + bold(24, y + 5, truncate(row["name"], 22), theme, 13)
                        + gauge(240, y, row.get("score", 0), theme)
                        + f'<text x="436" y="{y + 4}" font-size="10" font-weight="700" letter-spacing="1" '
                          f'fill="{theme["teal"]}">{esc(row["level"].upper())}</text>'
                        + sans(640, y + 5, fits(row.get("usage", ""), RIGHT - 640, 13), theme, 13, "muted") + "</g>")
            y += 32
        y += 18
    return document(WIDTH, int(y - 6), "Skills: matrix and learning tracker", body, theme)


def focus_svg(extra: dict, theme: dict) -> str:
    body = head("Current focus", "What gets the flight time", theme)
    body += tiles(HEAD + 22, [(f["area"], f["text"]) for f in extra.get("focus", [])], theme)
    return document(WIDTH, HEAD + 22 + 76 + 22, "Current focus", body, theme)


def grouped_rows(items: list[dict], theme: dict, row, height: float = 34) -> tuple[list[str], float]:
    """Rows grouped by their `group` key, in first-appearance order; `row(item, y)` draws one row."""
    groups: dict[str, list[dict]] = {}
    for item in items:
        groups.setdefault(item.get("group", ""), []).append(item)
    body, y = [], HEAD + 30
    for name, members in groups.items():
        if name:
            body.append(sub(y, name, theme))
            y += 14
        for index, item in enumerate(members):
            body.append(f"<g>{fade_in(0.05 * index)}{row(item, y)}</g>")
            y += height
        y += 16
    return body, y


def projects_svg(extra: dict, theme: dict) -> str:
    def row(item: dict, y: float) -> str:
        return (f'<line x1="24" y1="{y + 32}" x2="{RIGHT}" y2="{y + 32}" stroke="{theme["grid"]}" stroke-opacity="0.6"/>'
                + bold(24, y + 21, truncate(item["name"], 30), theme)
                + sans(330, y + 21, fits(item.get("type", ""), 340, 13), theme, 13, "muted")
                + status_mark(RIGHT, y + 17, item, theme))

    rows, y = grouped_rows(extra.get("projects", []), theme, row)
    body = head("Personal projects", "Software · game development · experiments", theme,
                f"{len(extra.get('projects', []))} projects")
    return document(WIDTH, int(y), "Personal projects", body + rows, theme)


def communities_svg(extra: dict, theme: dict) -> str:
    items = extra.get("communities", [])
    body = head("Communities", "Crew roster", theme, f"{sum(c.get('status') == 'active' for c in items)} active")
    y = HEAD + 22
    for index, item in enumerate(items):
        body.append(f"<g>{fade_in(0.06 * index)}"
                    f'<rect x="24" y="{y}" width="{WIDTH - 48}" height="44" rx="6" fill="{theme["tile"]}" '
                    f'fill-opacity="0.6"/>'
                    + bold(40, y + 20, truncate(item["name"], 24), theme, 15)
                    + sans(40, y + 36, fits(item.get("kind", ""), 220, 11), theme, 11, "muted")
                    + sans(300, y + 27, fits(item.get("role", ""), 400, 13), theme, 13)
                    + status_mark(RIGHT - 14, y + 22, item, theme) + "</g>")
        y += 52
    return document(WIDTH, int(y + 14), "Communities", body, theme)


def games_svg(extra: dict, theme: dict) -> str:
    items = extra.get("games", [])
    body = head("Games", "Hangar · current games", theme, f"{len(items)} games")
    body.append(f'<text x="560" y="{HEAD + 24}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">PROGRESS</text>'
                f'<text x="670" y="{HEAD + 24}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">LAST</text>')
    y = HEAD + 34
    for index, item in enumerate(items):
        body.append(f"<g>{fade_in(0.06 * index)}"
                    f'<line x1="24" y1="{y + 44}" x2="{RIGHT}" y2="{y + 44}" stroke="{theme["grid"]}" stroke-opacity="0.6"/>'
                    + bold(24, y + 18, truncate(item["name"], 34), theme)
                    + sans(24, y + 35, fits(item.get("notes", ""), 500, 12), theme, 12, "muted")
                    + f'<text x="560" y="{y + 25}" font-size="12" fill="{theme["text"]}">'
                      f'{esc(item.get("progress", "—"))}</text>'
                    + f'<text x="670" y="{y + 25}" font-size="12" fill="{theme["cyan"]}">{esc(item.get("last", ""))}</text>'
                    + status_mark(RIGHT, y + 21, item, theme) + "</g>")
        y += 48
    return document(WIDTH, int(y + 14), "Games", body, theme)


def setup_svg(extra: dict, theme: dict) -> str:
    groups: dict[str, list[dict]] = {}
    for item in extra.get("setup", []):
        groups.setdefault(item.get("group", ""), []).append(item)
    width = (WIDTH - 48 - 20) / 2
    body = head("Setup", "Machines · systems · sim hardware · peripherals", theme)
    names = list(groups)
    y = HEAD + 30
    for pair in range(0, len(names), 2):
        block_bottom = y
        for col, name in enumerate(names[pair:pair + 2]):
            x = 24 + col * (width + 20)
            body.append(sub(y, name, theme, x, width))
            ry = y + 14
            for index, item in enumerate(groups[name]):
                body.append(f"<g>{fade_in(0.05 * index)}"
                            f'<rect x="{x:.1f}" y="{ry}" width="{width:.1f}" height="40" rx="6" fill="{theme["tile"]}" '
                            f'fill-opacity="0.6"/>'
                            + bold(x + 12, ry + 17, truncate(item["name"], 22), theme, 13)
                            + sans(x + 12, ry + 32, fits(item.get("detail", ""), width - 150, 11), theme, 11, "muted")
                            + status_mark(x + width - 12, ry + 20, item, theme) + "</g>")
                ry += 46
            block_bottom = max(block_bottom, ry)
        y = block_bottom + 22
    return document(WIDTH, int(y - 8), "Setup", body, theme)


def logbook_svg(extra: dict, theme: dict) -> str:
    body = head("Logbook", "Statistics · timeline", theme)
    stats = extra.get("stats", [])
    width = (WIDTH - 48 - 12 * (max(len(stats), 1) - 1)) / max(len(stats), 1)
    for index, stat in enumerate(stats):
        x = 24 + index * (width + 12)
        body.append(f"<g>{fade_in(0.08 * index)}"
                    f'<rect x="{x:.1f}" y="{HEAD + 22}" width="{width:.1f}" height="64" rx="6" fill="{theme["tile"]}"/>'
                    f'<text x="{x + 14:.1f}" y="{HEAD + 44}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">'
                    f'{esc(fits(stat["label"].upper(), width - 28, 9, 0.6))}</text>'
                    + bold(x + 14, HEAD + 70, fits(stat["value"], width - 28, 15, 0.6), theme, 15, "cyan") + "</g>")
    timeline = extra.get("timeline", [])
    y = HEAD + 22 + 64 + 86
    body.append(sub(y - 50, "Timeline", theme))
    left, right = 170, WIDTH - 170  # Room for the centered event text at both ends
    step = (right - left) / max(len(timeline) - 1, 1)
    for i in range(len(timeline) - 1):
        body.append(f'<line x1="{left + i * step:.1f}" y1="{y}" x2="{left + (i + 1) * step:.1f}" y2="{y}" '
                    f'stroke="{theme["orange"]}" stroke-width="3"/>')
    for index, point in enumerate(timeline):
        x = left + index * step
        last = index == len(timeline) - 1
        if last:
            body.append(f'<circle cx="{x:.1f}" cy="{y}" r="13" fill="{theme["orange"]}" opacity="0.25"{glow(theme)}>'
                        f'<animate attributeName="r" values="11;15;11" dur="1.8s" repeatCount="indefinite"/></circle>'
                        f'<circle cx="{x:.1f}" cy="{y}" r="8" fill="{theme["orange"]}"/>'
                        f'<path d="{PLANE}" transform="translate({x:.1f} {y}) scale(0.75)" fill="{theme["bg"]}"/>')
        else:
            body.append(f'<circle cx="{x:.1f}" cy="{y}" r="7" fill="{theme["orange"]}"/>')
        body.append(f'<text x="{x:.1f}" y="{y - 18}" text-anchor="middle" font-size="13" font-weight="800" '
                    f'letter-spacing="1" fill="{theme["orange"]}">{esc(point["year"])}</text>')
        for line_index, line in enumerate(wrap(point["event"], min(step, 240) - 20, 12, SANS_RATIO, 2)):
            body.append(sans(x, y + 30 + line_index * 16, line, theme, 12, "text", "middle"))
    return document(WIDTH, int(y + 30 + 32 + 16), "Logbook: statistics and timeline", body, theme)


def achievements_svg(extra: dict, theme: dict) -> str:
    items = extra.get("achievements", [])
    body = head("Achievements", "Medals", theme, f"{len(items)} medals")
    y = HEAD + 22
    star = "M0 -6L1.8 -1.9L6 -1.9L2.6 0.8L3.7 5L0 2.6L-3.7 5L-2.6 0.8L-6 -1.9L-1.8 -1.9Z"
    for index, item in enumerate(items):
        cy = y + 20
        px = RIGHT - 70 - (text_width(item.get("category", "").upper(), 10) + 14)
        category, _ = pill(px, cy, item.get("category", ""), theme["teal"], theme, 10)
        body.append(f"<g>{fade_in(0.07 * index)}"
                    f'<circle cx="38" cy="{cy}" r="12" fill="{theme["tile"]}" stroke="{theme["orange"]}" stroke-width="2"/>'
                    f'<path d="{star}" transform="translate(38 {cy})" fill="{theme["orange"]}"/>'
                    + bold(62, cy + 5, fits(item["name"], px - 80, 14, 0.6), theme)
                    + category
                    + f'<text x="{RIGHT}" y="{cy + 4}" text-anchor="end" font-size="12" fill="{theme["muted"]}">'
                      f'{esc(item.get("date", ""))}</text></g>')
        y += 42
    return document(WIDTH, int(y + 14), "Achievements", body, theme)


PANELS = (
    ("header", header_svg, "Personal dashboard"),
    ("life", life_svg, "Life: current situation and interests"),
    ("goals", goals_svg, "Goals: short, medium and long term"),
    ("skills", skills_svg, "Skills matrix and learning tracker"),
    ("focus", focus_svg, "Current focus"),
    ("projects", projects_svg, "Personal projects"),
    ("communities", communities_svg, "Communities"),
    ("games", games_svg, "Games"),
    ("setup", setup_svg, "Setup: machines, systems, simulation hardware and peripherals"),
    ("logbook", logbook_svg, "Logbook: statistics and timeline"),
    ("achievements", achievements_svg, "Achievements"),
)


def extra_panels(profile: dict, extra: dict) -> dict[str, str]:
    """assets/extra file name -> SVG, for every panel, the live-feeds strip and the back button, in both themes."""
    files = {}
    for mode in MODES:
        theme = extra_theme(profile, extra, mode)
        for name, draw, _ in PANELS:
            files[f"{name}-{mode}.svg"] = draw(extra, theme)
        themed = {"theme": {mode: theme}}
        files[f"feeds-{mode}.svg"] = section_svg("Live feeds", "from other sites", mode, themed)
        back = {"label": "Main profile", "note": "Developer profile and projects"}
        files[f"back-{mode}.svg"] = link_svg(back, 0, mode, themed)
    return files


def extra_markdown(extra: dict) -> str:
    """EXTRA.md: the panels, the live images and a button back to the main profile."""
    blocks = ["<!-- Generated by scripts/render.py from extra.toml: edit extra.toml, not this file. -->"]
    for name, _, alt in PANELS:
        blocks.append(picture(f"assets/extra/{name}", alt, "100%"))
    feeds = []
    for feed in extra.get("feeds", []):
        image = f'<img src="{feed["image"]}" alt="{esc(feed["title"])}">'
        feeds.append(f'<a href="{feed["link"]}">{image}</a>' if feed.get("link") else image)
    if feeds:
        blocks.append(picture("assets/extra/feeds", "Live feeds from other sites", "100%"))
        blocks.append('<p align="center">\n' + "\n".join(feeds) + "\n</p>")
    blocks.append('<p align="center"><a href="README.md">'
                  + picture("assets/extra/back", "Back to the main profile", "32%") + "</a></p>")
    return "\n\n".join(blocks) + "\n"
