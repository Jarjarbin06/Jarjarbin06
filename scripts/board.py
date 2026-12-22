"""Departures board: one row per visible project with its code, version, language, last push and status."""

from __future__ import annotations

from projects import REMARKS, Project, flight_code, gate, push_date
from svg import MONO_RATIO, document, esc, fade_in, flap, glow, led, text_width, truncate

WIDTH = 960
HEAD, COLS, ROW, FOOT = 78, 30, 44, 18
CHAR = 15 * MONO_RATIO
# Status check rollup of the default branch head -> (status color key, LED behavior, legend label)
CHECKS = {
    "SUCCESS": ("stable", "fixed", "PASSED"),
    "FAILURE": ("deprecated", "fast", "FAILED"),
    "ERROR": ("deprecated", "fast", "FAILED"),
    "PENDING": ("development", "slow", "RUNNING"),
    "EXPECTED": ("development", "slow", "RUNNING"),
    None: ("unknown", "off", "NO CI"),
}


def check_led(project: Project, cy: float, theme: dict) -> str:
    key, behavior, _ = CHECKS.get(project.ci, CHECKS[None])
    return led(752, cy, theme["status"][key], behavior, theme, r=4.5)


def board_row(index: int, project: Project, codes: dict, theme: dict) -> str:
    top = HEAD + COLS + index * ROW
    cy = top + ROW / 2
    base = cy + 5
    remark, behavior = project.remark
    color = theme["status"][project.meta.state or "unknown"]
    out = [f"<g>{fade_in(0.12 * index)}"]
    if index % 2:
        out.append(f'<rect x="24" y="{top}" width="{WIDTH - 48}" height="{ROW}" fill="{theme["tile"]}" opacity="0.35"/>')
    out.append(f'<line x1="24" y1="{top}" x2="{WIDTH - 24}" y2="{top}" stroke="{theme["grid"]}"/>')

    out.append(flap(24, top + 7, 88, 30, theme))
    out.append(f'<text x="68" y="{base}" text-anchor="middle" font-size="15" font-weight="700" letter-spacing="1" '
               f'fill="{theme["cyan"]}">{esc(flight_code(project, codes))}</text>')

    name = truncate(project.name, 24)
    out.append(f'<text x="128" y="{base}" font-size="15" fill="{theme["text"]}">{esc(name)}</text>')
    x = 128 + len(name) * CHAR + 10
    if project.meta.is_kit:
        units = f"×{len(project.meta.tools)}"
        out.append(f'<text x="{x:.1f}" y="{base}" font-size="12" fill="{theme["muted"]}">{units}</text>')
        x += len(units) * 7.5 + 10
    if project.studio:
        out.append(f'<rect x="{x:.1f}" y="{cy - 8}" width="50" height="16" rx="8" fill="none" '
                   f'stroke="{theme["pink"]}" stroke-width="1"/>')
        out.append(f'<text x="{x + 25:.1f}" y="{cy + 3.5}" text-anchor="middle" font-size="9" font-weight="700" '
                   f'letter-spacing="1" fill="{theme["pink"]}">STUDIO</text>')

    version = truncate(project.meta.version or "—", 10)
    out.append(f'<text x="480" y="{base}" font-size="15" fill="{theme["teal"]}">{esc(version)}</text>')
    out.append(f'<text x="580" y="{base}" font-size="15" fill="{theme["text"]}">{esc(gate(project))}</text>')
    out.append(f'<text x="632" y="{base}" font-size="15" fill="{theme["muted"]}">{push_date(project.pushed_at)}</text>')
    out.append(check_led(project, cy, theme))

    out.append(flap(776, top + 7, 160, 30, theme))
    out.append(led(793, cy, color, behavior, theme))
    out.append(f'<text x="808" y="{base - 0.5}" font-size="14" font-weight="700" letter-spacing="1" '
               f'fill="{color}">{remark}</text>')
    out.append("</g>")
    return "".join(out)


def legend(top: float, theme: dict) -> tuple[str, float]:
    """How to read the board: every remark with its STATUS, then the listing rules. Returns the SVG and its bottom."""
    out = [f'<line x1="24" y1="{top - 14}" x2="{WIDTH - 24}" y2="{top - 14}" stroke="{theme["grid"]}"/>',
           f'<text x="24" y="{top + 3}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">LEGEND</text>']
    x, y = 96.0, top
    for state, (remark, _) in REMARKS.items():
        if state is None:
            continue
        label = f"{remark} = {state}"
        width = 12 + text_width(label, 9) + 16
        if x + width > WIDTH - 24:
            x, y = 96.0, y + 18
        color = theme["status"][state]
        out.append(f'<circle cx="{x + 4:.1f}" cy="{y}" r="3.5" fill="{color}"/>'
                   f'<text x="{x + 12:.1f}" y="{y + 3}" font-size="9" font-weight="700" fill="{color}">'
                   f'{esc(remark)}</text>'
                   f'<text x="{x + 12 + text_width(remark + " ", 9):.1f}" y="{y + 3}" font-size="9" '
                   f'fill="{theme["muted"]}">= {esc(state)}</text>')
        x += width
    y += 20
    x = 96.0
    out.append(f'<text x="{x}" y="{y + 3}" font-size="9" letter-spacing="1" fill="{theme["muted"]}">CI</text>')
    x += 24
    for state in ("SUCCESS", "FAILURE", "PENDING", None):
        key, behavior, label = CHECKS[state]
        color = theme["status"][key]
        out.append(led(x + 4, y, color, "off" if behavior == "off" else "fixed", {**theme, "glow": False}, r=3.5))
        out.append(f'<text x="{x + 12:.1f}" y="{y + 3}" font-size="9" font-weight="700" fill="{color}">'
                   f"{label}</text>")
        x += 12 + text_width(label, 9) + 16
    y += 20
    out.append(f'<text x="96" y="{y + 3}" font-size="9" letter-spacing="1" fill="{theme["muted"]}">'
               f"ONLY REPOSITORIES WITH STATUS AND VERSION ARE LISTED · ×N = KIT OF N TOOLS · "
               f"STUDIO = JARJARBIN-STUDIO</text>")
    return "".join(out), y + 3


def board_svg(projects: list[Project], config: dict, mode: str) -> str:
    theme = config["theme"][mode]
    codes = config.get("codes", {})
    key, bottom = legend(HEAD + COLS + ROW * len(projects) + 30, theme)
    height = int(bottom + FOOT)
    body = [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>DEPARTURES</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">'
        f"JARBIN CONTROL · FLIGHT INFORMATION</text>",
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{len(projects)} FLIGHTS</text>',
        f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
        f'fill="{theme["muted"]}">SYNCED FROM VERSION · STATUS · BADGES</text>',
        f'<rect x="24" y="{HEAD - 4}" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]
    for x, label in ((24, "FLIGHT"), (128, "DESTINATION"), (480, "VERSION"), (580, "GATE"), (632, "LAST PUSH"),
                     (742, "CI"), (776, "REMARK")):
        body.append(f'<text x="{x}" y="{HEAD + 20}" font-size="10" letter-spacing="2" '
                    f'fill="{theme["muted"]}">{label}</text>')
    body += [board_row(i, p, codes, theme) for i, p in enumerate(projects)]
    body.append(key)
    title = f"Departures board: {len(projects)} projects with version, language, last push and status"
    return document(WIDTH, height, title, body, theme)
