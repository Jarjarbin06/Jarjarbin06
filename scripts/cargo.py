"""Cargo manifest: the Python packages published on PyPI, their latest version and their whole history.

The top section lists every package with its latest version; the bottom section lists every
version of every package, newest first. The latest upload of the profile glows in pink.
"""

from __future__ import annotations

from projects import WORD_RE, Project, flight_code, push_date
from svg import SANS_RATIO, document, esc, fade_in, flap, glow, heading, text_width, truncate, version_tiles

WIDTH = 960
TOP, ROW = 96, 40
COLS = 5


def acronym(name: str) -> str:
    """JarTest -> JT, Console -> CONS, jarbin-toolkit -> JT."""
    words = WORD_RE.findall(name.replace("-", " ").replace("_", " ").title() if name.islower() else name)
    if len(words) >= 2:
        return "".join(w[0] for w in words).upper()[:5]
    return (words[0] if words else name)[:4].upper()


def code_of(package: dict, projects: dict[str, Project], codes: dict) -> str:
    """Kit tool: acronym of the tool; whole repository: its flight code; else the initials of the name."""
    if package.get("component"):
        return acronym(package["component"])
    project = projects.get(package.get("repository") or "")
    if project:
        return flight_code(project, codes)
    return acronym(package["name"])


def manifest_row(index: int, package: dict, code: str, hot: bool, theme: dict) -> str:
    top = TOP + index * ROW
    cy = top + ROW / 2
    version, uploaded, _ = package["releases"][-1]
    tone = theme["pink"] if hot else theme["cyan"]
    width = 16 + text_width(version, 14)
    tool = bool(package.get("component"))
    indent = 22 if tool else 0
    out = [f"<g>{fade_in(0.08 * index, 0.4)}"]
    if index % 2:
        out.append(f'<rect x="28" y="{top}" width="{WIDTH - 56}" height="{ROW}" fill="{theme["tile"]}" opacity="0.35"/>')
    if tool:  # Branch from the kit package above
        out.append(f'<path d="M44 {top - 6}V{cy}H{36 + indent - 4}" fill="none" stroke="{theme["teal"]}" '
                   f'stroke-opacity="0.6"/>')
    out += [
        flap(36 + indent, cy - 13, 64, 26, theme),
        f'<text x="{68 + indent}" y="{cy + 4.5}" text-anchor="middle" font-size="12" font-weight="700" '
        f'letter-spacing="1" fill="{theme["cyan"]}">{esc(code)}</text>',
        f'<text x="{114 + indent}" y="{cy + 5}" font-size="{13 if tool else 14}" font-weight="700" '
        f'fill="{theme["text"]}">{esc(truncate(package["name"], 24 - indent // 8))}</text>',
        f'<text class="sans" x="350" y="{cy + 4.5}" font-size="12" fill="{theme["muted"]}">'
        f"{esc(truncate(package['summary'], int(330 / (12 * SANS_RATIO))))}</text>",
        flap(WIDTH - 140 - width, cy - 13, width, 26, theme),
        f'<text x="{WIDTH - 140 - width / 2:.1f}" y="{cy + 5}" text-anchor="middle" font-size="14" font-weight="700" '
        f'fill="{tone}"{glow(theme) if hot else ""}>{esc(version)}</text>',
        f'<text x="{WIDTH - 40}" y="{cy + 4}" text-anchor="end" font-size="11" fill="{theme["muted"]}">'
        f"{push_date(uploaded)}</text>",
        "</g>",
    ]
    return "".join(out)


def history(packages: list[dict], codes_by_name: dict[str, str], top: float, latest: str,
            theme: dict) -> tuple[list[str], float]:
    """Every version of every package, newest first; returns the SVG and its bottom."""
    out = [f'<text x="28" y="{top}" font-size="13" font-weight="800" letter-spacing="4" fill="{theme["orange"]}"'
           f"{glow(theme)}>VERSION HISTORY</text>",
           f'<text x="{WIDTH - 28}" y="{top}" text-anchor="end" font-size="10" letter-spacing="2" '
           f'fill="{theme["muted"]}">EVERY UPLOAD · NEWEST FIRST</text>',
           f'<line x1="28" y1="{top + 10}" x2="{WIDTH - 28}" y2="{top + 10}" stroke="{theme["grid"]}"/>']
    y = top + 34
    for group, package in enumerate(packages):
        releases = package["releases"]
        count = len(releases)
        out.append(f"<g>{fade_in(0.6 + 0.15 * group, 0.4)}"
                   f"{flap(28, y - 13, 64, 26, theme)}"
                   f'<text x="60" y="{y + 4.5}" text-anchor="middle" font-size="12" font-weight="700" '
                   f'letter-spacing="1" fill="{theme["cyan"]}">{esc(codes_by_name[package["name"]])}</text>'
                   f'<text x="106" y="{y + 5}" font-size="14" font-weight="700" fill="{theme["text"]}">'
                   f"{esc(package['name'])}</text>"
                   f'<text x="{WIDTH - 28}" y="{y + 5}" text-anchor="end" font-size="10" letter-spacing="2" '
                   f'fill="{theme["muted"]}">{count} VERSION{"" if count == 1 else "S"} · '
                   f"{push_date(releases[0][1])} → {push_date(releases[-1][1])}</text>")
        y += 24
        tiles = []
        for position, (version, uploaded, yanked) in enumerate(reversed(releases)):
            newest = position == 0
            if yanked:
                tone = theme["muted"]
            elif newest and f"{package['name']} {version}" == latest:
                tone = theme["pink"]
            else:
                tone = theme["cyan"]
            tiles.append((version, "YANKED" if yanked else push_date(uploaded), tone, newest))
        svg, used = version_tiles(tiles, 28, y, WIDTH - 56, theme, COLS)
        out += svg
        y += used + 32
        out.append("</g>")
    return out, y - 20


def cargo_svg(packages: list[dict] | None, projects: list[Project], config: dict, mode: str) -> str | None:
    """packages: the "pypi" entry of data.json, latest upload first; None when there is no package."""
    packages = [p for p in packages or [] if p.get("releases")]
    if not packages:
        return None
    theme = config["theme"][mode]
    by_repo = {p.full_name: p for p in projects}
    codes = {p["name"]: code_of(p, by_repo, config.get("codes", {})) for p in packages}
    versions = sum(len(p["releases"]) for p in packages)
    newest = max(packages, key=lambda p: (p["releases"][-1][1], p["name"]))
    latest = f"{newest['name']} {newest['releases'][-1][0]}"
    body = heading(WIDTH, "CARGO MANIFEST", "PYTHON PACKAGES ON PYPI",
                   f"{len(packages)} PACKAGE{'' if len(packages) == 1 else 'S'}",
                   f"{versions} VERSIONS · LATEST {latest.upper()}", theme)
    body += [manifest_row(i, p, codes[p["name"]], p is newest, theme) for i, p in enumerate(packages)]
    log, end = history(packages, codes, TOP + ROW * len(packages) + 44, latest, theme)
    body += log
    title = (f"Cargo manifest: {len(packages)} Python packages on PyPI, {versions} versions, "
             f"latest upload {latest}")
    return document(WIDTH, int(end + 20), title, body, theme)
