"""Banner: the JJB emblem, name, tagline, motto, counters and a scrolling ticker.

The emblem is lit (neon ring, rotating inner ring, glowing ATC light) when a visible project was
pushed within [banner].active_days, and on standby otherwise.
"""

from __future__ import annotations

import math
from datetime import date

from projects import Project, days_since, flight_code, push_date
from svg import MONO_RATIO, document, esc, fade_in, glow, led, truncate

WIDTH, HEIGHT = 960, 240
CX, CY = 120, 104  # Emblem center
TICKER_Y, TICKER_H = 206, 34
GAMEPAD = ("M86 74H154A18 18 0 0 1 172 92L176 112A12 12 0 0 1 154 118L146 108H94L86 118"
           "A12 12 0 0 1 64 112L68 92A18 18 0 0 1 86 74Z")


def is_active(projects: list[Project], today: date, days: int) -> bool:
    ages = [d for d in (days_since(p.pushed_at, today) for p in projects) if d is not None]
    return bool(ages) and min(ages) <= days


def emblem(theme: dict, active: bool) -> str:
    ring = "url(#neon)" if active else theme["muted"]
    accent = theme["orange"] if active else theme["muted"]
    lit = glow(theme) if active else ""
    out = [
        f'<circle cx="{CX}" cy="{CY}" r="72" fill="{theme["panel"]}" fill-opacity="0.85" stroke="{ring}" '
        f'stroke-width="4"{lit}/>',
        f'<g><circle cx="{CX}" cy="{CY}" r="62" fill="none" stroke="{theme["teal"]}" stroke-width="1.2" '
        f'stroke-dasharray="4 6" opacity="{0.8 if active else 0.35}"/>',
    ]
    if active:
        out.append(f'<animateTransform attributeName="transform" type="rotate" from="0 {CX} {CY}" '
                   f'to="360 {CX} {CY}" dur="24s" repeatCount="indefinite"/>')
    out.append("</g>")
    out.append(f'<path d="{GAMEPAD}" fill="{theme["tile"]}" stroke="{accent}" stroke-width="2.5" '
               f'stroke-linejoin="round"/>')
    pad = theme["cyan"] if active else theme["muted"]
    out.append(f'<rect x="90" y="83" width="8" height="20" rx="1.5" fill="{pad}"/>')
    out.append(f'<rect x="84" y="89" width="20" height="8" rx="1.5" fill="{pad}"/>')
    for (x, y), key in zip(((146, 85), (154, 93), (146, 101), (138, 93)), ("pink", "orange", "teal", "cyan")):
        out.append(f'<circle cx="{x}" cy="{y}" r="3.6" fill="{theme[key] if active else theme["muted"]}"/>')
    out.append(f'<text x="{CX + 2}" y="152" text-anchor="middle" font-size="24" font-weight="800" letter-spacing="4" '
               f'fill="{theme["text"]}">JJB</text>')
    return "".join(out)


def tile(x: float, y: float, label: str, value: str, color: str, theme: dict, delay: float, light: str = "") -> str:
    return (f"<g>{fade_in(delay)}"
            f'<rect x="{x}" y="{y}" width="166" height="40" rx="5" fill="{theme["tile"]}"/>'
            f'<text x="{x + 12}" y="{y + 14}" font-size="9" letter-spacing="2" fill="{theme["muted"]}">'
            f"{esc(label)}</text>{light}"
            f'<text x="{x + (28 if light else 12)}" y="{y + 32}" font-size="16" font-weight="700" letter-spacing="1" '
            f'fill="{color}">{esc(value)}</text></g>')


def ticker(items: list[str], theme: dict) -> str:
    """Endless scrolling strip: the text is repeated and the group slides by exactly one copy."""
    size = 12
    text = "   ·   ".join(items) + "   ·   "
    width = len(text) * size * MONO_RATIO
    copies = math.ceil(WIDTH / width) + 1
    base = TICKER_Y + TICKER_H / 2 + 4
    out = [
        f'<rect x="0" y="{TICKER_Y}" width="{WIDTH}" height="{TICKER_H}" fill="{theme["tile"]}" opacity="0.9"/>',
        f'<rect x="0" y="{TICKER_Y}" width="{WIDTH}" height="1.5" fill="url(#neon)"/>',
        "<g>",
    ]
    for i in range(copies):
        out.append(f'<text x="{i * width:.1f}" y="{base}" font-size="{size}" letter-spacing="0" textLength="{width:.1f}" '
                   f'lengthAdjust="spacing" fill="{theme["muted"]}">{esc(text)}</text>')
    out.append(f'<animateTransform attributeName="transform" type="translate" from="0 0" to="{-width:.1f} 0" '
               f'dur="{width / 40:.1f}s" repeatCount="indefinite"/>')
    out.append("</g>")
    return "".join(out)


def banner_svg(projects: list[Project], config: dict, mode: str, today: date) -> str:
    """projects: the visible projects, most recently pushed first."""
    theme = config["theme"][mode]
    profile, settings = config["profile"], config.get("banner", {})
    active = is_active(projects, today, settings.get("active_days", 7))
    modules = sum(len(p.meta.tools) if p.meta.is_kit else 1 for p in projects)
    on_time = sum(p.meta.state == "stable" for p in projects)
    latest = projects[0] if projects else None

    x0 = 232
    body = [
        emblem(theme, active),
        f'<text x="{x0}" y="70" font-size="44" font-weight="800" letter-spacing="4" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(profile["name"].upper())}</text>',
        f'<text x="{x0 + 2}" y="100" font-size="14" fill="{theme["teal"]}">'
        f'{esc(truncate(profile.get("tagline", ""), 83))}</text>',
        f'<text x="{x0 + 2}" y="126" font-size="12" letter-spacing="4" fill="{theme["pink"]}">'
        f'{esc(profile.get("motto", "").upper())}</text>',
        tile(x0, 146, "FLIGHTS", str(len(projects)), theme["cyan"], theme, 0.1),
        tile(x0 + 178, 146, "MODULES", str(modules), theme["cyan"], theme, 0.25),
        tile(x0 + 356, 146, "ON TIME", str(on_time), theme["status"]["stable"], theme, 0.4),
    ]
    atc_label = f"ATC · {push_date(latest.pushed_at)}" if latest else "ATC"
    atc_color = theme["status"]["stable"] if active else theme["muted"]
    light = led(x0 + 534 + 16, 146 + 26, atc_color, "pulse" if active else "off", theme, r=4.5)
    body.append(tile(x0 + 534, 146, atc_label, "ACTIVE" if active else "STANDBY", atc_color, theme, 0.55, light))

    items = list(settings.get("ticker", []))
    if latest:
        code = flight_code(latest, config.get("codes", {}))
        items.insert(0, f"LATEST PUSH {code} {latest.name} {latest.meta.version or ''} {push_date(latest.pushed_at)}")
    current = [y["name"] for y in config.get("epitech", {}).get("years", []) if y["state"] == "current"]
    if current:
        items.insert(1, f"{config['epitech']['program']} · {current[0].upper()} IN PROGRESS")
    body.append(ticker([i.upper() for i in items], theme))

    title = f"{profile['name']}: {profile.get('tagline', '')}"
    return document(WIDTH, HEIGHT, title, body, theme)
