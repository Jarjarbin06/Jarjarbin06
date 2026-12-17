"""Small panels that replace the README's markdown: section header strips and link buttons."""

from __future__ import annotations

import re

from svg import document, esc, glow, truncate

STRIP_W, STRIP_H = 960, 64
BUTTON_W, BUTTON_H = 300, 60
ACCENTS = ("orange", "pink", "cyan", "teal")


def plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 'S'}"


def section_svg(title: str, counts: str, mode: str, config: dict) -> str:
    """Header strip of a README section: neon marker, title, counts and a thin underline."""
    theme = config["theme"][mode]
    body = [
        f'<rect x="24" y="18" width="4" height="28" rx="2" fill="{theme["orange"]}"{glow(theme)}/>',
        f'<text x="42" y="40" font-size="20" font-weight="800" letter-spacing="4" '
        f'fill="{theme["orange"]}"{glow(theme)}>{esc(title.upper())}</text>',
        f'<text x="{STRIP_W - 28}" y="38" text-anchor="end" font-size="11" font-weight="700" letter-spacing="2" '
        f'fill="{theme["pink"]}">{esc(counts.upper())}</text>',
        f'<rect x="24" y="54" width="{STRIP_W - 48}" height="1.5" rx="1" fill="url(#neon)" opacity="0.8"/>',
    ]
    return document(STRIP_W, STRIP_H, f"{title}: {counts}", body, theme, radius=12)


def link_svg(link: dict, index: int, mode: str, config: dict) -> str:
    """Button for one [[links]] entry: accent bar, label, note and a chevron."""
    theme = config["theme"][mode]
    accent = theme[ACCENTS[index % len(ACCENTS)]]
    body = [
        f'<rect x="0" y="0" width="5" height="{BUTTON_H}" fill="{accent}"{glow(theme)}/>',
        f'<text x="22" y="27" font-size="14" font-weight="700" fill="{theme["text"]}">'
        f'{esc(truncate(link["label"], 26))}</text>',
        f'<text class="sans" x="22" y="45" font-size="11" fill="{theme["muted"]}">'
        f'{esc(truncate(link.get("note", ""), 40))}</text>',
        f'<path d="M{BUTTON_W - 30} 23L{BUTTON_W - 22} 30L{BUTTON_W - 30} 37" fill="none" stroke="{theme["cyan"]}" '
        f'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>',
    ]
    return document(BUTTON_W, BUTTON_H, f"{link['label']}: {link.get('note', '')}", body, theme, radius=10)


def slug(text: str) -> str:
    """Status & Versioning -> status-versioning"""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
