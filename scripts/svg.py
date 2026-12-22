"""SVG building blocks shared by every generated panel: frame, background, LED, pill, text.

Everything is drawn natively: a README image cannot load fonts, images or shields.io badges.
"""

from __future__ import annotations

from xml.sax.saxutils import escape as _escape

MONO = "ui-monospace,'JetBrains Mono','Fira Code',Menlo,Consolas,monospace"
SANS = "-apple-system,'Segoe UI',Ubuntu,'Noto Sans',Helvetica,Arial,sans-serif"
MONO_RATIO = 0.6  # Width of a monospace glyph / font size
SANS_RATIO = 0.55  # Average width of a sans glyph / font size

# Named colors shields.io accepts, for badges that do not use a hex value
NAMED_COLORS = {
    "brightgreen": "44CC11",
    "green": "97CA00",
    "yellowgreen": "A4A61D",
    "yellow": "DFB317",
    "orange": "FE7D37",
    "red": "E05D44",
    "blue": "007EC6",
    "lightgrey": "9F9F9F",
    "lightgray": "9F9F9F",
    "grey": "555555",
    "gray": "555555",
    "purple": "800080",
    "black": "000000",
    "white": "FFFFFF",
}


def esc(text: str) -> str:
    return _escape(text, {'"': "&quot;"})


def text_width(text: str, size: float, ratio: float = MONO_RATIO, spacing: float = 0) -> float:
    return len(text) * (size * ratio + spacing)


def truncate(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def wrap(text: str, width: float, size: float, ratio: float, lines: int) -> list[str]:
    """Greedy word wrap on an approximate glyph width; the last kept line ends with … if cut."""
    per_line = max(1, int(width / (size * ratio)))
    out: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= per_line:
            current = candidate
            continue
        if current:
            out.append(current)
        current = word if len(word) <= per_line else truncate(word, per_line)
    if current:
        out.append(current)
    if len(out) > lines:
        out = out[:lines]
        last = out[-1]
        out[-1] = last + " …" if len(last) + 2 <= per_line else last[: per_line - 1] + "…"
    return out


# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------

def to_rgb(color: str) -> tuple[int, int, int] | None:
    value = NAMED_COLORS.get(color.lower(), color).lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    if len(value) != 6:
        return None
    try:
        return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    except ValueError:
        return None


def luminance(rgb: tuple[int, int, int]) -> float:
    def channel(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable(color: str, theme: dict, minimum: float = 3.0) -> str:
    """The badge color, lightened on a dark theme or darkened on a light one until it reads on the background."""
    rgb = to_rgb(color)
    if rgb is None:
        return theme["muted"]
    bg = to_rgb(theme["bg"])
    target = (255, 255, 255) if luminance(bg) < 0.5 else (0, 0, 0)
    for step in range(11):
        mixed = tuple(round(c + (t - c) * step / 10) for c, t in zip(rgb, target))
        if contrast(mixed, bg) >= minimum:
            return "#{:02X}{:02X}{:02X}".format(*mixed)
    return theme["text"]


# ---------------------------------------------------------------------------
# Frame
# ---------------------------------------------------------------------------

def glow(theme: dict) -> str:
    return ' filter="url(#glow)"' if theme["glow"] else ""


def document(width: int, height: int, title: str, body: list[str], theme: dict, radius: int = 16) -> str:
    """Root element, shared defs (glow, grid, scanlines, neon gradient) and the panel background."""
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-labelledby="title">',
        f'<title id="title">{esc(title)}</title>',
        f"<style>text{{font-family:{MONO}}} .sans{{font-family:{SANS}}}</style>",
        "<defs>",
        '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
        f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" '
        f'stroke="{theme["grid"]}" stroke-width="1" opacity="{0.45 if theme["glow"] else 0.8}"/></pattern>',
        '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1" fill="#000" opacity="0.18"/></pattern>',
        f'<linearGradient id="neon" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{theme["orange"]}"/>'
        f'<stop offset="0.5" stop-color="{theme["pink"]}"/><stop offset="1" stop-color="{theme["cyan"]}"/>'
        f"</linearGradient>",
        f'<clipPath id="frame"><rect width="{width}" height="{height}" rx="{radius}"/></clipPath>',
        "</defs>",
        '<g clip-path="url(#frame)">',
        f'<rect width="{width}" height="{height}" fill="{theme["bg"]}"/>',
        f'<rect width="{width}" height="{height}" fill="url(#grid)"/>',
    ]
    if theme["glow"]:
        out.append(f'<rect width="{width}" height="{height}" fill="url(#scan)"/>')
    out += body
    out.append("</g>")
    out.append(f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="{radius}" fill="none" '
               f'stroke="{theme["grid"]}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def fade_in(delay: float, duration: float = 0.5) -> str:
    """Opacity animation for a <g>: hidden until delay, then fades in. Without SMIL the group simply shows."""
    total = delay + duration
    return (f'<animate attributeName="opacity" values="0;0;1" keyTimes="0;{delay / total:.3f};1" '
            f'dur="{total:.2f}s" fill="freeze"/>')


# ---------------------------------------------------------------------------
# Widgets
# ---------------------------------------------------------------------------

def led(cx: float, cy: float, color: str, behavior: str, theme: dict, r: float = 5) -> str:
    """Status light: fixed, slow / fast blink, pulse, dim, off (outline) or dashed (no data)."""
    out = []
    if theme["glow"] and behavior not in ("off", "dashed"):
        halo = f'<circle cx="{cx}" cy="{cy}" r="{r + 4}" fill="{color}" opacity="0.28" filter="url(#glow)">'
        if behavior in ("slow", "fast"):
            dur = "2s" if behavior == "slow" else "0.8s"
            halo += f'<animate attributeName="opacity" values="0.28;0.04;0.28" dur="{dur}" repeatCount="indefinite"/>'
        out.append(halo + "</circle>")
    if behavior == "off":
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="1.5"/>')
    elif behavior == "dashed":
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="1.5" '
                   f'stroke-dasharray="2 2"/>')
    else:
        opacity = ' opacity="0.45"' if behavior == "dim" else ""
        anim = ""
        if behavior in ("slow", "fast"):
            dur = "2s" if behavior == "slow" else "0.8s"
            anim = f'<animate attributeName="opacity" values="1;0.2;1" dur="{dur}" repeatCount="indefinite"/>'
        elif behavior == "pulse":
            anim = f'<animate attributeName="r" values="{r};{r + 1.5};{r}" dur="1.6s" repeatCount="indefinite"/>'
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"{opacity}>{anim}</circle>')
    return "".join(out)


def pill(x: float, cy: float, label: str, color: str, theme: dict, size: float = 10) -> tuple[str, float]:
    """Outlined tag drawn from a badge color; returns the SVG and its width."""
    label = label.upper()
    tone = readable(color, theme, 4.5)
    width = text_width(label, size) + 14
    svg = (f'<rect x="{x:.1f}" y="{cy - 9:.1f}" width="{width:.1f}" height="18" rx="9" fill="{tone}" '
           f'fill-opacity="0.12" stroke="{tone}" stroke-opacity="0.7"/>'
           f'<text x="{x + width / 2:.1f}" y="{cy + size * 0.35:.1f}" text-anchor="middle" font-size="{size}" '
           f'font-weight="700" letter-spacing="0" fill="{tone}">{esc(label)}</text>')
    return svg, width


def flap(x: float, y: float, width: float, height: float, theme: dict) -> str:
    """Split-flap tile: rounded cell crossed by a thin hinge line."""
    mid = y + height / 2
    return (f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="4" fill="{theme["tile"]}"/>'
            f'<line x1="{x}" y1="{mid}" x2="{x + width}" y2="{mid}" stroke="{theme["bg"]}" stroke-opacity="0.7"/>')


def stat_tile(x: float, y: float, label: str, value: str, theme: dict) -> tuple[str, float]:
    """Flap tile holding a value, its label on the right; returns the SVG and its total width."""
    width = 14 + text_width(value, 14)
    svg = (f"{flap(x, y, width, 26, theme)}"
           f'<text x="{x + width / 2:.1f}" y="{y + 18}" text-anchor="middle" font-size="14" font-weight="700" '
           f'fill="{theme["cyan"]}">{esc(value)}</text>'
           f'<text x="{x + width + 8:.1f}" y="{y + 17}" font-size="10" letter-spacing="2" '
           f'fill="{theme["muted"]}">{esc(label)}</text>')
    return svg, width + 8 + text_width(label, 10, spacing=2)


def heading(width: int, title: str, subtitle: str, count: str, note: str, theme: dict,
            compact: bool = False) -> list[str]:
    """Panel header: glowing title, subtitle, count and note on the right, neon rule.

    compact: the smaller header of a half-width panel.
    """
    if compact:
        margin, size, spacing, base, gap, rule, small = 24, 20, 4, 40, 18, 68, 10
    else:
        margin, size, spacing, base, gap, rule, small = 28, 26, 6, 44, 20, 74, 11
    right = width - margin
    return [
        f'<text x="{margin}" y="{base}" font-size="{size}" font-weight="800" letter-spacing="{spacing}" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(title)}</text>',
        f'<text x="{margin + 2}" y="{base + gap}" font-size="{small}" letter-spacing="{spacing // 2 + 1}" '
        f'fill="{theme["teal"]}">{esc(subtitle)}</text>',
        f'<text x="{right}" y="{base}" text-anchor="end" font-size="{small + 2}" font-weight="700" '
        f'letter-spacing="{spacing // 2}" fill="{theme["pink"]}">{esc(count)}</text>',
        f'<text x="{right}" y="{base + gap}" text-anchor="end" font-size="{small - 1}" letter-spacing="2" '
        f'fill="{theme["muted"]}">{esc(note)}</text>',
        f'<rect x="{margin}" y="{rule}" width="{width - 2 * margin}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]


def bars(values: list[int], labels: list[str], x: float, y: float, width: float, height: float, theme: dict,
         delay: float = 0) -> list[str]:
    """Vertical bars sharing a baseline at y + height; the highest one glows in cyan, values on top."""
    if not values:
        return []
    top = max(values) or 1
    slot = width / len(values)
    bar = max(4.0, slot - 10)
    out = [f'<line x1="{x}" y1="{y + height + 0.5}" x2="{x + width}" y2="{y + height + 0.5}" '
           f'stroke="{theme["grid"]}"/>']
    for index, (value, label) in enumerate(zip(values, labels)):
        left = x + index * slot + (slot - bar) / 2
        tall = height * value / top
        peak = value == top and value > 0
        color = theme["cyan"] if peak else theme["teal"]
        out.append(
            f"<g>{fade_in(delay + 0.05 * index, 0.3)}"
            f'<rect x="{left:.1f}" y="{y + height - tall:.1f}" width="{bar:.1f}" height="{max(tall, 1):.1f}" rx="2" '
            f'fill="{color}" fill-opacity="{1 if peak else 0.7}"{glow(theme) if peak else ""}/>'
            f'<text x="{left + bar / 2:.1f}" y="{y + height - tall - 4:.1f}" text-anchor="middle" font-size="9" '
            f'fill="{theme["text"] if peak else theme["muted"]}">{value}</text>'
            f'<text x="{left + bar / 2:.1f}" y="{y + height + 14:.1f}" text-anchor="middle" font-size="9" '
            f'letter-spacing="1" fill="{theme["muted"]}">{esc(label)}</text></g>'
        )
    return out


def version_tiles(items: list[tuple[str, str, str, bool]], x0: float, y: float, width: float, theme: dict,
                  cols: int = 5, height: float = 24, gap: float = 8) -> tuple[list[str], float]:
    """Grid of version tiles, left to right then top to bottom.

    items: (version, note on the right, color, outlined). Returns the SVG and the height used.
    """
    tile_w = (width - (cols - 1) * gap) / cols
    out = []
    for position, (label, note, tone, outlined) in enumerate(items):
        col, row = position % cols, position // cols
        x = x0 + col * (tile_w + gap)
        top = y + row * (height + 6)
        stroke = f' stroke="{tone}" stroke-opacity="0.7"' if outlined else ""
        out.append(f'<rect x="{x:.1f}" y="{top}" width="{tile_w:.1f}" height="{height}" rx="5" '
                   f'fill="{theme["tile"]}"{stroke}/>'
                   f'<rect x="{x + 8:.1f}" y="{top + height / 2 - 3}" width="6" height="6" fill="{tone}" '
                   f'transform="rotate(45 {x + 11:.1f} {top + height / 2})"/>'
                   f'<text x="{x + 22:.1f}" y="{top + 16}" font-size="12" font-weight="700" fill="{tone}">'
                   f"{esc(truncate(label, 11))}</text>"
                   f'<text x="{x + tile_w - 8:.1f}" y="{top + 16}" text-anchor="end" font-size="10" '
                   f'fill="{theme["muted"]}">{esc(note)}</text>')
    rows = (len(items) + cols - 1) // cols
    return out, rows * (height + 6) - 6 if rows else 0
