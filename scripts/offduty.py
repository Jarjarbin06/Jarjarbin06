"""Off-duty panel: communities (crew roster) and simulators (hangar) from [[offduty]] in profile.toml."""

from __future__ import annotations

from svg import document, esc, fade_in, flap, glow, led, text_width, truncate

WIDTH = 960
HEAD, ROW, FOOT = 88, 56, 14
COLUMNS = (("crew", "CREW ROSTER", 24), ("hangar", "HANGAR", 500))
COLUMN_W = 436

# status -> (label, theme status color, LED behavior)
DUTY = {
    "active": ("ON DUTY", "stable", "fixed"),
    "occasional": ("STANDBY", "development", "slow"),
    "paused": ("OFF", "WIP", "dim"),
    "archived": ("RETIRED", "archived", "off"),
}


def entry_row(entry: dict, x: float, top: float, theme: dict, delay: float) -> str:
    label, status, behavior = DUTY.get(entry.get("status", "active"), DUTY["active"])
    color = theme["status"][status]
    cy = top + 22
    right = x + COLUMN_W
    label_x = right - text_width(label, 11, spacing=1)
    room = label_x - 24 - (x + 78)
    name_room, role_room = int(room / 9), int(room / 6.6)
    return (f"<g>{fade_in(delay)}"
            f"{flap(x, top + 6, 64, 32, theme)}"
            f'<text x="{x + 32}" y="{cy + 5}" text-anchor="middle" font-size="13" font-weight="700" '
            f'letter-spacing="1" fill="{theme["cyan"]}">{esc(entry.get("code", "")[:5].upper())}</text>'
            f'<text x="{x + 78}" y="{cy - 1}" font-size="15" font-weight="700" fill="{theme["text"]}">'
            f'{esc(truncate(entry["name"], name_room))}</text>'
            f'<text x="{x + 78}" y="{cy + 15}" font-size="11" fill="{theme["muted"]}">'
            f'{esc(truncate(entry.get("role", ""), role_room))}</text>'
            f"{led(label_x - 10, cy, color, behavior, theme, r=4.5)}"
            f'<text x="{right}" y="{cy + 4}" text-anchor="end" font-size="11" font-weight="700" letter-spacing="1" '
            f'fill="{color}">{label}</text></g>')


def offduty_svg(config: dict, mode: str) -> str:
    theme = config["theme"][mode]
    entries = config.get("offduty", [])
    groups = {key: [e for e in entries if e.get("kind") == key] for key, _, _ in COLUMNS}
    rows = max((len(g) for g in groups.values()), default=0)
    height = HEAD + rows * ROW + FOOT
    body = [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>OFF-DUTY</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">'
        f"COMMUNITIES · SIMULATORS</text>",
        f'<rect x="24" y="74" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{len(groups["crew"])} CREW · {len(groups["hangar"])} HANGAR</text>',
    ]
    for key, title, x in COLUMNS:
        body.append(f'<text x="{x}" y="{HEAD + 2}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
                    f"{title}</text>")
        for index, entry in enumerate(groups[key]):
            body.append(entry_row(entry, x, HEAD + 8 + index * ROW, theme, 0.1 * index))
    title = "Off-duty: " + ", ".join(e["name"] for e in entries)
    return document(WIDTH, height + 8, title, body, theme)
