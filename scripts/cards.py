"""Module cards (one project) and racks (a kit and its tools), linked from the README sections."""

from __future__ import annotations

import math

from metadata import Component
from projects import DESCRIPTIVE_KEYS, Project, flight_code, gate, kit_tags, language_color, push_date, tool_label
from svg import MONO_RATIO, SANS_RATIO, document, esc, fade_in, flap, led, pill, readable, text_width, truncate, wrap

CARD_W, CARD_H = 470, 196
RACK_W = 960
SLOT_COLS, SLOT_H, SLOT_GAP = 3, 52, 12


def project_tags(project: Project) -> list[tuple[str, str]]:
    """Language first, then the descriptive tags of the whole project."""
    lead = project.lead
    language = lead.get("language") if lead else None
    tags = [(language, language_color(project) or "7c7c7c")] if language else []
    return tags + kit_tags(project)


def tool_tags(project: Project, tool: Component) -> list[tuple[str, str]]:
    """Tags of a tool that the kit does not already show, at most two."""
    shared = {value for value, _ in kit_tags(project)}
    tags = [(b.value, b.color) for key in DESCRIPTIVE_KEYS for b in tool.badges if b.key == key]
    return [t for t in tags if t[0] not in shared][:2]


def pills(tags: list[tuple[str, str]], x: float, cy: float, limit: float, theme: dict, size: float = 10) -> str:
    """Pills left to right; a pill that would cross `limit` is dropped with the ones after it."""
    out = []
    for value, color in tags:
        svg, width = pill(x, cy, value, color, theme, size)
        if x + width > limit:
            break
        out.append(svg)
        x += width + 6
    return "".join(out)


def header(project: Project, config: dict, theme: dict, width: int, x0: float) -> list[str]:
    """Code tile, title, silkscreen line (version, gate, last push), remark with LED, Studio tag."""
    remark, behavior = project.remark
    color = theme["status"][project.meta.state or "unknown"]
    right = width - 20 - (14 if width == RACK_W else 0)
    remark_x = right - text_width(remark, 11, spacing=1)
    code = flight_code(project, config.get("codes", {}))
    title_room = int((remark_x - 22 - (x0 + 78)) / (17 * MONO_RATIO))
    silkscreen = f"REV {project.meta.version or '—'} · GATE {gate(project)} · {push_date(project.pushed_at)}"
    out = [
        flap(x0, 18, 64, 26, theme),
        f'<text x="{x0 + 32}" y="36" text-anchor="middle" font-size="13" font-weight="700" letter-spacing="1" '
        f'fill="{theme["cyan"]}">{esc(code)}</text>',
        f'<text x="{x0 + 78}" y="37" font-size="17" font-weight="700" fill="{theme["text"]}">'
        f"{esc(truncate(project.name, title_room))}</text>",
        f'<text x="{x0 + 78}" y="58" font-size="10" letter-spacing="1" fill="{theme["muted"]}">'
        f"{esc(silkscreen)}</text>",
        led(remark_x - 10, 32, color, behavior, theme, r=4.5),
        f'<text x="{right}" y="36" text-anchor="end" font-size="11" font-weight="700" letter-spacing="1" '
        f'fill="{color}">{remark}</text>',
    ]
    if project.studio:
        out.append(f'<rect x="{right - 50}" y="48" width="50" height="16" rx="8" fill="none" stroke="{theme["pink"]}"/>')
        out.append(f'<text x="{right - 25}" y="59.5" text-anchor="middle" font-size="9" font-weight="700" '
                   f'letter-spacing="1" fill="{theme["pink"]}">STUDIO</text>')
    return out


def stripe(project: Project, theme: dict, height: int, x: float = 0) -> str:
    color = readable(language_color(project) or theme["muted"], theme, 2.0)
    return f'<rect x="{x}" y="0" width="6" height="{height}" fill="{color}"/>'


def description(project: Project, x: float, y: float, width: float, lines: int, theme: dict) -> str:
    text = project.description.strip() or "No description."
    fill = theme["text"] if project.description.strip() else theme["muted"]
    out = []
    for i, line in enumerate(wrap(text, width, 13, SANS_RATIO, lines)):
        out.append(f'<text class="sans" x="{x}" y="{y + i * 18}" font-size="13" fill="{fill}" fill-opacity="0.9">'
                   f"{esc(line)}</text>")
    return "".join(out)


def card_svg(project: Project, config: dict, mode: str) -> str:
    theme = config["theme"][mode]
    body = [stripe(project, theme, CARD_H)]
    body += header(project, config, theme, CARD_W, 22)
    body.append(f'<line x1="22" y1="72" x2="{CARD_W - 20}" y2="72" stroke="{theme["grid"]}"/>')
    body.append(description(project, 22, 96, CARD_W - 44, 3, theme))
    body.append(pills(project_tags(project), 22, 168, CARD_W - 20, theme))
    title = f"{project.name}: {project.description or 'no description'}"
    return document(CARD_W, CARD_H, title, body, theme, radius=12)


def rack_ears(height: int, theme: dict) -> str:
    out = []
    for x in (0, RACK_W - 14):
        out.append(f'<rect x="{x}" y="0" width="14" height="{height}" fill="{theme["tile"]}"/>')
        for y in range(24, height - 12, 40):
            out.append(f'<circle cx="{x + 7}" cy="{y}" r="3" fill="{theme["bg"]}" stroke="{theme["muted"]}" '
                       f'stroke-width="1"/>')
    return "".join(out)


def rack_svg(project: Project, config: dict, mode: str, used: dict[str | None, int] | None = None) -> str:
    """used: projects using the kit (None) and each of its tools, from the DEPENDS files."""
    theme = config["theme"][mode]
    used = used or {}
    tools = project.meta.tools
    tags = {tool.name: tool_tags(project, tool) for tool in tools}
    # Slots shrink to one line when no tool has tags of its own
    slot_h = SLOT_H if any(tags.values()) else 36
    rows = math.ceil(len(tools) / SLOT_COLS)
    top = 176
    height = top + rows * (slot_h + SLOT_GAP) - SLOT_GAP + 22
    x0, inner = 36, RACK_W - 36 - 34

    body = [rack_ears(height, theme), stripe(project, theme, height, 14)]
    body += header(project, config, theme, RACK_W, x0)
    body.append(f'<line x1="{x0}" y1="72" x2="{RACK_W - 34}" y2="72" stroke="{theme["grid"]}"/>')
    body.append(description(project, x0, 96, inner, 2, theme))
    body.append(pills(project_tags(project), x0, 136, RACK_W - 34, theme))
    inventory = f"{len(tools)} TOOLS"
    if used.get(None):
        inventory += f" · USED BY {used[None]} PROJECT{'' if used[None] == 1 else 'S'}"
    body.append(f'<text x="{x0}" y="{top - 10}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">'
                f"{inventory}</text>")

    slot_w = (inner - (SLOT_COLS - 1) * SLOT_GAP) / SLOT_COLS
    for index, tool in enumerate(tools):
        col, row = index % SLOT_COLS, index // SLOT_COLS
        x = x0 + col * (slot_w + SLOT_GAP)
        y = top + row * (slot_h + SLOT_GAP)
        users = used.get(tool.name, 0)
        room = slot_w - 40 - (34 if users else 0)
        label = truncate(tool_label(project, tool), int(room / (14 * MONO_RATIO)))
        line = y + 16 if slot_h == SLOT_H else y + slot_h / 2
        gauge = (f'<text x="{x + slot_w - 10:.1f}" y="{line + 4}" text-anchor="end" font-size="11" '
                 f'font-weight="700" fill="{theme["pink"]}"><title>used by {users} project'
                 f'{"" if users == 1 else "s"}</title>×{users}</text>') if users else ""
        body.append(
            f"<g>{fade_in(0.08 * index)}"
            f'<rect x="{x:.1f}" y="{y}" width="{slot_w:.1f}" height="{slot_h}" rx="6" fill="{theme["tile"]}"/>'
            f'<circle cx="{x + 14:.1f}" cy="{line}" r="3" fill="{theme["teal"]}"/>'
            f'<text x="{x + 26:.1f}" y="{line + 5}" font-size="14" font-weight="700" fill="{theme["text"]}">'
            f"{esc(label)}</text>{gauge}"
            f"{pills(tags[tool.name], x + 26, y + 38, x + slot_w - 8, theme, 9)}</g>"
        )
    title = f"{project.name} kit: {len(tools)} tools"
    return document(RACK_W, height, title, body, theme, radius=12)


def card_or_rack(project: Project, config: dict, mode: str, used: dict[str | None, int] | None = None) -> str:
    return rack_svg(project, config, mode, used) if project.meta.is_kit else card_svg(project, config, mode)
