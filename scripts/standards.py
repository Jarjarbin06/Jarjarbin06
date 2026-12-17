"""Standards pages (standards/*.md): SVG panels drawn from standards.toml, in the main profile theme.

Each page: a header, its rules, one reference panel specific to the standard, the copyable snippets
(code blocks, since text in an image cannot be copied) and buttons to the other pages.
"""

from __future__ import annotations

from markup import picture
from projects import REMARKS
from strips import link_svg, section_svg
from svg import SANS_RATIO, document, esc, fade_in, glow, led, luminance, pill, text_width, to_rgb, truncate, wrap

WIDTH, HEAD = 960, 78
RIGHT = WIDTH - 24
MODES = ("dark", "light")
NEED = {"required": "stable", "recommended": "maintained", "optional": "archived"}
ASSET_DIR = "../assets/standards"  # Seen from standards/*.md


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def head(title: str, subtitle: str, theme: dict, right: str = "") -> list[str]:
    return [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(title.upper())}</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">{esc(subtitle.upper())}</text>',
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{esc(right.upper())}</text>',
        f'<rect x="24" y="74" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]


def sub(y: float, label: str, theme: dict) -> str:
    return (f'<text x="24" y="{y}" font-size="10" font-weight="700" letter-spacing="2" fill="{theme["teal"]}">'
            f'{esc(label.upper())}</text>'
            f'<line x1="{24 + text_width(label, 10, spacing=2) + 10:.1f}" y1="{y - 3.5}" x2="{RIGHT}" y2="{y - 3.5}" '
            f'stroke="{theme["grid"]}"/>')


def sans(x: float, y: float, text: str, theme: dict, size: float = 13, color: str = "text") -> str:
    return f'<text class="sans" x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{theme[color]}">{esc(text)}</text>'


def shield(x: float, cy: float, key: str, value: str, color: str, size: float = 11) -> tuple[str, float]:
    """Two-tone static badge as shields.io draws it: grey key, colored value."""
    key_w, value_w = text_width(key, size) + 12, text_width(value, size) + 12
    fill = "#" + color.lstrip("#")
    rgb = to_rgb(color) or (124, 124, 124)
    ink = "#FFFFFF" if luminance(rgb) < 0.45 else "#1A2130"
    top = cy - 10
    return (f'<rect x="{x:.1f}" y="{top}" width="{key_w + value_w:.1f}" height="20" rx="3" fill="{fill}"/>'
            f'<rect x="{x:.1f}" y="{top}" width="{key_w:.1f}" height="20" rx="3" fill="#555555"/>'
            f'<rect x="{x + key_w - 3:.1f}" y="{top}" width="3" height="20" fill="#555555"/>'
            f'<text x="{x + key_w / 2:.1f}" y="{cy + 4}" text-anchor="middle" font-size="{size}" fill="#FFFFFF">'
            f'{esc(key)}</text>'
            f'<text x="{x + key_w + value_w / 2:.1f}" y="{cy + 4}" text-anchor="middle" font-size="{size}" '
            f'fill="{ink}">{esc(value)}</text>'), key_w + value_w


# ---------------------------------------------------------------------------
# Panels shared by every page
# ---------------------------------------------------------------------------

def header_svg(page: dict, theme: dict) -> str:
    body = [
        f'<text x="28" y="34" font-size="11" font-weight="700" letter-spacing="3" fill="{theme["teal"]}">'
        f"JARJARBIN06 STANDARD</text>",
        f'<text x="28" y="74" font-size="34" font-weight="800" letter-spacing="4" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(page["title"].upper())}</text>',
        f'<rect x="24" y="90" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]
    y = 120
    for line in wrap(page["purpose"], WIDTH - 56, 15, SANS_RATIO, 2):
        body.append(sans(28, y, line, theme, 15))
        y += 22
    x = 28
    y += 10
    for file in page.get("files", []):
        color = theme["status"][NEED.get(file.get("need", "optional"), "archived")]
        svg, width = pill(x, y, f'{file["name"]} · {file.get("need", "optional")}', color, theme, 11)
        body.append(svg)
        x += width + 10
    return document(WIDTH, int(y + 28), f'{page["title"]} standard: {page["purpose"]}', body, theme)


def rules_svg(page: dict, theme: dict) -> str:
    body = head("Rules", page["title"], theme, f'{sum(len(g["items"]) for g in page.get("rules", []))} rules')
    y = HEAD + 30
    number = 1
    for group in page.get("rules", []):
        body.append(sub(y, group["group"], theme))
        y += 22
        for item in group["items"]:
            lines = wrap(item, RIGHT - 80, 14, SANS_RATIO, 3)
            body.append(f"<g>{fade_in(0.04 * number)}"
                        f'<rect x="24" y="{y - 14}" width="40" height="22" rx="4" fill="{theme["tile"]}"/>'
                        f'<text x="44" y="{y + 1}" text-anchor="middle" font-size="11" font-weight="700" '
                        f'fill="{theme["cyan"]}">{number:02d}</text>'
                        + "".join(sans(80, y + 1 + i * 19, line, theme, 14) for i, line in enumerate(lines)) + "</g>")
            y += len(lines) * 19 + 12
            number += 1
        y += 14
    return document(WIDTH, int(y - 4), f'{page["title"]} rules', body, theme)


# ---------------------------------------------------------------------------
# Reference panels, one per standard
# ---------------------------------------------------------------------------

def states_svg(page: dict, theme: dict) -> str:
    """The nine states with their LED and remark on the departures board, their shields color and their use."""
    states = page["states"]
    body = head("States", "Lifecycle · departures board remark · use", theme, f"{len(states)} states")
    y = HEAD + 26
    for x, label in ((24, "STATE"), (230, "SHIELDS COLOR"), (380, "BOARD"), (520, "USE")):
        body.append(f'<text x="{x}" y="{y}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">{label}</text>')
    y += 16
    for index, state in enumerate(states):
        remark, behavior = REMARKS.get(state["name"], REMARKS[None])
        color = theme["status"].get(state["name"], theme["status"]["unknown"])
        lines = wrap(state["use"], RIGHT - 520, 12, SANS_RATIO, 2)
        height = max(34, 14 + len(lines) * 16)
        cy = y + height / 2
        badge, _ = pill(230, cy, state["shields"], state["shields"], theme, 10)
        body.append(f"<g>{fade_in(0.05 * index)}"
                    f'<line x1="24" y1="{y + height}" x2="{RIGHT}" y2="{y + height}" stroke="{theme["grid"]}"/>'
                    + led(36, cy, color, behavior, theme, r=5)
                    + f'<text x="52" y="{cy + 5}" font-size="14" font-weight="700" fill="{theme["text"]}">'
                      f'{esc(state["name"])}</text>'
                    + badge
                    + f'<text x="380" y="{cy + 4}" font-size="11" font-weight="700" letter-spacing="1" '
                      f'fill="{color}">{esc(remark)}</text>'
                    + "".join(sans(520, cy + 4 - (len(lines) - 1) * 8 + i * 16, line, theme, 12, "muted")
                              for i, line in enumerate(lines)) + "</g>")
        y += height
    return document(WIDTH, int(y + 20), f'{page["title"]}: the nine states', body, theme)


def categories_svg(page: dict, theme: dict) -> str:
    """A line's anatomy, then every official value of each badge key, drawn as shields badges."""
    categories = page["categories"]
    body = head("Categories", "Line anatomy · official values", theme,
                f"{sum(len(c['values']) for c in categories)} values")
    y = HEAD + 30
    body.append(sub(y, "One line, in this order", theme))
    y += 30
    x = 24
    sample = [(c["key"], c["values"][0]["value"], c["values"][0]["color"]) for c in categories]
    for index, (key, value, color) in enumerate(sample):
        svg, width = shield(x, y, key, value, color)
        body.append(f"<g>{fade_in(0.06 * index)}{svg}</g>")
        x += width + 4
    y += 40
    for category in categories:
        body.append(sub(y, category["key"], theme))
        y += 24
        x = 24
        for value in category["values"]:
            svg, width = shield(x, y, category["key"], value["value"], value["color"])
            if x + width > RIGHT:
                x, y = 24, y + 28
                svg, width = shield(x, y, category["key"], value["value"], value["color"])
            body.append(svg)
            x += width + 10
        y += 34
    return document(WIDTH, int(y - 4), f'{page["title"]}: official badge values', body, theme)


def resolution_svg(page: dict, theme: dict) -> str:
    """How entries resolve, and what the profile does with each kind of target."""
    body = head("Resolution", "Entries · what the profile does", theme)
    y = HEAD + 30
    body.append(sub(y, "Entries", theme))
    y += 18
    for index, example in enumerate(page.get("examples", [])):
        entry = example["entry"]
        width = text_width(entry, 13) + 24
        body.append(f"<g>{fade_in(0.06 * index)}"
                    f'<rect x="24" y="{y}" width="{width:.1f}" height="28" rx="4" fill="{theme["tile"]}"/>'
                    f'<text x="36" y="{y + 19}" font-size="13" font-weight="700" fill="{theme["cyan"]}">{esc(entry)}</text>'
                    f'<path d="M{24 + width + 14:.1f} {y + 14}h26m-7 -6l7 6l-7 6" fill="none" stroke="{theme["teal"]}" '
                    f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
                    + sans(24 + width + 56, y + 19, example["reads"], theme, 13) + "</g>")
        y += 38
    y += 16
    body.append(sub(y, "On the profile", theme))
    y += 14
    for index, case in enumerate(page.get("behaviors", [])):
        status = case.get("status", "unknown")
        color = theme["status"].get(status, theme["status"]["unknown"])
        behavior = "dashed" if status == "unknown" else ("off" if status == "archived" else "fixed")
        body.append(f"<g>{fade_in(0.06 * index)}"
                    f'<line x1="24" y1="{y + 40}" x2="{RIGHT}" y2="{y + 40}" stroke="{theme["grid"]}"/>'
                    + led(36, y + 20, color, behavior, theme, r=5)
                    + f'<text x="52" y="{y + 25}" font-size="13" font-weight="700" fill="{theme["text"]}">'
                      f'{esc(truncate(case["case"], 42))}</text>'
                    + sans(460, y + 25, truncate(case["effect"], 70), theme, 13, "muted") + "</g>")
        y += 40
    return document(WIDTH, int(y + 20), f'{page["title"]}: resolution', body, theme)


def flow_svg(page: dict, theme: dict) -> str:
    """The sync chain as boxes with a pulse running through them, then the token settings."""
    flow = page.get("flow", [])
    body = head("Flow", "From a metadata change to the profile", theme)
    count = max(len(flow), 1)
    gap = 34
    box_w = (WIDTH - 48 - gap * (count - 1)) / count
    y = HEAD + 26
    path = f"M24 {y + 22}H{RIGHT}"
    body.append(f'<path d="{path}" stroke="{theme["teal"]}" stroke-opacity="0.4" stroke-width="2"/>')
    for index, step in enumerate(flow):
        x = 24 + index * (box_w + gap)
        body.append(f"<g>{fade_in(0.12 * index)}"
                    f'<rect x="{x:.1f}" y="{y}" width="{box_w:.1f}" height="44" rx="6" fill="{theme["tile"]}" '
                    f'stroke="{theme["grid"]}"/>'
                    f'<text x="{x + box_w / 2:.1f}" y="{y + 27}" text-anchor="middle" font-size="12" font-weight="700" '
                    f'letter-spacing="1" fill="{theme["orange"] if index == count - 1 else theme["cyan"]}">'
                    f'{esc(step["step"].upper())}</text>'
                    + "".join(f'<text class="sans" x="{x + box_w / 2:.1f}" y="{y + 66 + i * 15}" text-anchor="middle" '
                              f'font-size="11" fill="{theme["muted"]}">{esc(line)}</text>'
                              for i, line in enumerate(wrap(step["detail"], box_w - 8, 11, SANS_RATIO, 3))) + "</g>")
    body.append(f'<circle r="4" fill="{theme["cyan"]}"{glow(theme)}><animateMotion path="{path}" dur="3s" '
                f'repeatCount="indefinite"/></circle>')
    y += 66 + 3 * 15 + 22
    body.append(sub(y, "PROFILE_DISPATCH_TOKEN", theme))
    y += 14
    for index, row in enumerate(page.get("token", [])):
        body.append(f"<g>{fade_in(0.05 * index)}"
                    f'<line x1="24" y1="{y + 34}" x2="{RIGHT}" y2="{y + 34}" stroke="{theme["grid"]}"/>'
                    f'<text x="24" y="{y + 22}" font-size="11" font-weight="700" letter-spacing="1" '
                    f'fill="{theme["muted"]}">{esc(row["setting"].upper())}</text>'
                    + sans(250, y + 22, row["value"], theme, 14) + "</g>")
        y += 34
    return document(WIDTH, int(y + 20), f'{page["title"]}: flow and token', body, theme)


REFERENCES = {"states": states_svg, "categories": categories_svg, "examples": resolution_svg, "flow": flow_svg}


def reference_for(page: dict):
    for key, draw in REFERENCES.items():
        if key in page:
            return draw
    return None


# ---------------------------------------------------------------------------
# Files and Markdown
# ---------------------------------------------------------------------------

def nav_targets(pages: list[dict]) -> list[dict]:
    return [{"id": p["id"], "label": p["title"], "note": "Standard", "href": f'{p["id"]}.md'} for p in pages] + [
        {"id": "profile", "label": "Main profile", "note": "Back to the README", "href": "../README.md"}]


def standards_panels(profile: dict, standards: dict) -> dict[str, str]:
    """assets/standards file name -> SVG for every page panel, the snippets strip and the navigation buttons."""
    pages = standards.get("pages", [])
    files = {}
    for mode in MODES:
        theme = profile["theme"][mode]
        themed = {"theme": {mode: theme}}
        for page in pages:
            files[f'{page["id"]}-header-{mode}.svg'] = header_svg(page, theme)
            files[f'{page["id"]}-rules-{mode}.svg'] = rules_svg(page, theme)
            draw = reference_for(page)
            if draw:
                files[f'{page["id"]}-reference-{mode}.svg'] = draw(page, theme)
        files[f"snippets-{mode}.svg"] = section_svg("Copy & paste", "plain text below", mode, themed)
        for index, target in enumerate(nav_targets(pages)):
            files[f'nav-{target["id"]}-{mode}.svg'] = link_svg(target, index, mode, themed)
    return files


def page_markdown(page: dict, pages: list[dict]) -> str:
    blocks = ["<!-- Generated by scripts/render.py from standards.toml: edit standards.toml, not this file. -->"]
    blocks.append(picture(f'{ASSET_DIR}/{page["id"]}-header', f'{page["title"]} standard: {page["purpose"]}', "100%"))
    blocks.append(picture(f'{ASSET_DIR}/{page["id"]}-rules', f'{page["title"]} rules', "100%"))
    if reference_for(page):
        blocks.append(picture(f'{ASSET_DIR}/{page["id"]}-reference', f'{page["title"]} reference', "100%"))
    if page.get("snippets"):
        blocks.append(picture(f"{ASSET_DIR}/snippets", "Copy and paste", "100%"))
        for snippet in page["snippets"]:
            blocks.append(f'**{snippet["label"]}**\n\n```{snippet.get("lang", "text")}\n{snippet["code"]}\n```')
    buttons = []
    for target in nav_targets(pages):
        if target["id"] == page["id"]:
            continue
        image = picture(f'{ASSET_DIR}/nav-{target["id"]}', f'{target["label"]}: {target["note"]}', "32%")
        buttons.append(f'<a href="{target["href"]}">{image}</a>')
    blocks.append('<p align="center">\n' + "\n".join(buttons) + "\n</p>")
    return "\n\n".join(blocks) + "\n"


def standards_pages(standards: dict) -> dict[str, str]:
    """standards/<id>.md -> Markdown for every page."""
    pages = standards.get("pages", [])
    return {f'{page["id"]}.md': page_markdown(page, pages) for page in pages}
