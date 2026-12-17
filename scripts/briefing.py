"""Briefing panel: who is at the controls, the EPITECH flight plan and the stack."""

from __future__ import annotations

from svg import SANS_RATIO, document, esc, fade_in, glow, pill, text_width, wrap

WIDTH = 960
HEAD = 78
TAG_X, TEXT_X = 24, 134
LINE_H, GAP = 21, 12
# Small plane pointing right, drawn around (0, 0)
PLANE = "M7 0L1 2L-2 8L-4 8L-2 2L-6 1.5L-7.5 4L-9 4L-8 0L-9 -4L-7.5 -4L-6 -1.5L-2 -2L-4 -8L-2 -8L1 -2Z"


def tag(y: float, label: str, theme: dict) -> str:
    return (f'<rect x="{TAG_X}" y="{y - 12}" width="96" height="20" rx="4" fill="{theme["tile"]}"/>'
            f'<text x="{TAG_X + 48}" y="{y + 2}" text-anchor="middle" font-size="10" font-weight="700" '
            f'letter-spacing="1.5" fill="{theme["cyan"]}">{esc(label)}</text>')


def flight_plan(y: float, config: dict, theme: dict) -> str:
    """EPITECH years as waypoints: flown legs are solid, the current leg is a moving dashed line."""
    years = config["epitech"]["years"]
    left, right = TEXT_X + 16, WIDTH - 60
    step = (right - left) / max(len(years) - 1, 1)
    stable, muted, orange = theme["status"]["stable"], theme["muted"], theme["orange"]
    out = [tag(y, "FLIGHT PLAN", theme)]
    for i in range(len(years) - 1):
        x1, x2 = left + i * step, left + (i + 1) * step
        done = years[i + 1]["state"] in ("passed", "current")
        if done:
            out.append(f'<line x1="{x1:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y}" stroke="{stable}" stroke-width="3"/>')
        else:
            moving = years[i]["state"] == "current"
            anim = ('<animate attributeName="stroke-dashoffset" from="20" to="0" dur="1.2s" repeatCount="indefinite"/>'
                    if moving else "")
            color = orange if moving else muted
            out.append(f'<line x1="{x1:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y}" stroke="{color}" stroke-width="2" '
                       f'stroke-dasharray="6 4" stroke-opacity="{0.9 if moving else 0.5}">{anim}</line>')
    for i, year in enumerate(years):
        x = left + i * step
        state = year["state"]
        if state == "passed":
            out.append(f'<circle cx="{x:.1f}" cy="{y}" r="8" fill="{stable}"/>'
                       f'<path d="M{x - 3.5:.1f} {y}l2.5 2.5l5 -5" fill="none" stroke="{theme["bg"]}" '
                       f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
        elif state == "current":
            out.append(f'<circle cx="{x:.1f}" cy="{y}" r="13" fill="{orange}" opacity="0.25"{glow(theme)}>'
                       f'<animate attributeName="r" values="11;15;11" dur="1.8s" repeatCount="indefinite"/></circle>'
                       f'<circle cx="{x:.1f}" cy="{y}" r="8" fill="{orange}"/>'
                       f'<path d="{PLANE}" transform="translate({x:.1f} {y}) scale(0.75)" fill="{theme["bg"]}"/>')
        else:
            out.append(f'<circle cx="{x:.1f}" cy="{y}" r="7" fill="{theme["bg"]}" stroke="{muted}" stroke-width="2"/>')
        color = orange if state == "current" else (theme["text"] if state == "passed" else muted)
        out.append(f'<text x="{x:.1f}" y="{y + 28}" text-anchor="middle" font-size="11" font-weight="700" '
                   f'letter-spacing="1" fill="{color}">{esc(year["name"].upper())}</text>')
    return "".join(out)


def stack_rows(y: float, items: list[dict], theme: dict) -> tuple[str, float]:
    """Stack pills wrapped on as many rows as needed; returns the SVG and the y after the last row."""
    out = [tag(y, "STACK", theme)]
    x = TEXT_X
    for item in items:
        width = text_width(item["name"].upper(), 11) + 14
        if x + width > WIDTH - 24:
            x, y = TEXT_X, y + 28
        svg, width = pill(x, y - 2, item["name"], item["color"], theme, 11)
        out.append(svg)
        x += width + 8
    return "".join(out), y


def briefing_svg(config: dict, mode: str) -> str:
    theme = config["theme"][mode]
    briefing = config.get("briefing", {})
    epitech = config["epitech"]
    current = next((y["name"] for y in epitech["years"] if y["state"] == "current"), None)
    body = [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>BRIEFING</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">WHO IS AT THE CONTROLS</text>',
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{esc((current or "").upper() + " IN PROGRESS" if current else "")}</text>',
        f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
        f'fill="{theme["muted"]}">{esc(epitech["program"].upper())}</text>',
        f'<rect x="24" y="74" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]
    y = HEAD + 30
    for index, line in enumerate(briefing.get("lines", [])):
        rows = wrap(line["text"], WIDTH - TEXT_X - 28, 14, SANS_RATIO, 2)
        group = [f"<g>{fade_in(0.1 * index)}", tag(y, line["tag"], theme)]
        for row_index, row in enumerate(rows):
            group.append(f'<text class="sans" x="{TEXT_X}" y="{y + 3 + row_index * LINE_H}" font-size="14" '
                         f'fill="{theme["text"]}">{esc(row)}</text>')
        body.append("".join(group) + "</g>")
        y += len(rows) * LINE_H + GAP
    y += 14
    body.append(flight_plan(y, config, theme))
    y += 58
    stack, y = stack_rows(y, briefing.get("stack", []), theme)
    body.append(stack)
    height = int(y + 28)
    title = "Briefing: " + " ".join(line["text"] for line in briefing.get("lines", []))
    return document(WIDTH, height, title, body, theme)
