"""HTML snippets shared by the generated Markdown pages."""

from __future__ import annotations

import html


def picture(path: str, alt: str, width: str) -> str:
    """<picture> switching between the -dark and -light variants of an asset."""
    alt = html.escape(alt, quote=True)
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{path}-dark.svg">'
            f'<source media="(prefers-color-scheme: light)" srcset="{path}-light.svg">'
            f'<img src="{path}-dark.svg" width="{width}" alt="{alt}"></picture>')
