"""Radio log: the latest public contributions, as an ATC transcript.

Pushes, pull requests, merges, issues, new repositories and releases, newest first. fetch.py
already left out private repositories and the ones the profile ignores.
"""

from __future__ import annotations

from projects import push_date
from svg import document, esc, fade_in, heading, truncate

WIDTH = 960
TOP, ROW, ROWS = 96, 28, 8
KINDS = {  # kind -> (label, theme color)
    "PUSH": ("PUSH", "teal"),
    "PR": ("PR OPEN", "cyan"),
    "MERGE": ("MERGED", "pink"),
    "ISSUE": ("ISSUE", "orange"),
    "NEW": ("NEW REPO", "text"),
    "RELEASE": ("RELEASE", "stable"),
}


def callsign(repository: str, owners: list[str]) -> str:
    """owner/name -> name for the profile's own owners."""
    owner, _, name = repository.partition("/")
    return name if owner in owners else repository


def color(kind: str, theme: dict) -> str:
    key = KINDS.get(kind, (kind, "muted"))[1]
    return theme["status"]["stable"] if key == "stable" else theme[key]


PRIORITY = ("RELEASE", "MERGE", "PR", "ISSUE", "NEW", "PUSH")  # Order of the kinds inside one transmission


def transmissions(events: list[list[str]]) -> list[tuple[str, str, list[tuple[str, str]]]]:
    """Group the events by day and repository: (day, repository, [(kind, text), ...]), newest first."""
    groups: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for when, kind, repository, text in events:
        groups.setdefault((when, repository), []).append((kind, text))
    out = []
    for (when, repository), items in groups.items():
        items.sort(key=lambda item: PRIORITY.index(item[0]) if item[0] in PRIORITY else len(PRIORITY))
        out.append((when, repository, items))
    return out


def row(index: int, transmission: tuple[str, str, list[tuple[str, str]]], owners: list[str], theme: dict) -> str:
    when, repository, items = transmission
    top = TOP + index * ROW
    base = top + 18
    out = [f"<g>{fade_in(0.15 * index, 0.3)}"]
    if index % 2:
        out.append(f'<rect x="28" y="{top}" width="{WIDTH - 56}" height="{ROW}" fill="{theme["tile"]}" '
                   f'opacity="0.35"/>')
    out += [
        f'<text x="40" y="{base}" font-size="12" fill="{theme["muted"]}">{push_date(when + "T")}</text>',
        f'<text x="132" y="{base}" font-size="13" font-weight="700" fill="{theme["cyan"]}">'
        f"{esc(truncate(callsign(repository, owners), 24))}</text>",
    ]
    kinds = list(dict.fromkeys(kind for kind, _ in items))[:3]
    for position, kind in enumerate(kinds):
        tone = color(kind, theme)
        x = 352 + position * 80
        out.append(f'<rect x="{x}" y="{top + 6}" width="74" height="16" rx="8" fill="{tone}" fill-opacity="0.12" '
                   f'stroke="{tone}" stroke-opacity="0.7"/>'
                   f'<text x="{x + 37}" y="{top + 17.5}" text-anchor="middle" font-size="9" font-weight="700" '
                   f'fill="{tone}">{KINDS.get(kind, (kind, ""))[0]}</text>')
    text = " · ".join(text for _, text in items)
    out.append(f'<text class="sans" x="600" y="{base}" font-size="13" fill="{theme["text"]}" fill-opacity="0.9">'
               f"{esc(truncate(text, 46))}</text></g>")
    return "".join(out)


def radio_svg(events: list[list[str]] | None, config: dict, mode: str) -> str | None:
    """events: the "radio" entry of data.json, newest first; None when there is nothing to log."""
    if not events:
        return None
    theme = config["theme"][mode]
    owners = config["sources"]["owners"]
    shown = transmissions(events)[:ROWS]
    height = TOP + ROW * len(shown) + 30
    body = heading(WIDTH, "RADIO LOG", "LATEST PUBLIC CONTRIBUTIONS", f"LAST CONTACT {push_date(shown[0][0] + 'T')}",
                   "PUSH · PR · MERGE · ISSUE · RELEASE", theme)
    body += [row(i, item, owners, theme) for i, item in enumerate(shown)]
    cursor_y = TOP + ROW * len(shown) + 14
    body.append(f'<rect x="40" y="{cursor_y - 9}" width="8" height="12" fill="{theme["cyan"]}">'
                f'<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></rect>')
    title = f"Radio log: the {len(shown)} latest transmissions, last on {shown[0][0]}"
    return document(WIDTH, height, title, body, theme)
