"""Render README.md and the SVG assets from profile.toml and generated/data.json.

The output is deterministic (same inputs, same bytes) and files are only rewritten when
their content changes. The lint report goes to stdout and, in GitHub Actions, to the job summary.

Usage: python3 scripts/render.py   (no network: run scripts/fetch.py first to refresh data.json)
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from files import write_if_changed
from metadata import RepoMeta, read_repo

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "profile.toml"
DATA = ROOT / "generated" / "data.json"
TEMPLATE = ROOT / "README_template.md"
README = ROOT / "README.md"
ASSETS = ROOT / "assets"

# STATUS -> (remark on the board, LED behavior)
REMARKS = {
    "stable": ("ON TIME", "fixed"),
    "maintained": ("EN ROUTE", "fixed"),
    "development": ("BOARDING", "slow"),
    "WIP": ("TAXIING", "fast"),
    "testing": ("TEST FLIGHT", "pulse"),
    "experimental": ("PROTOTYPE", "pulse"),
    "frozen": ("PARKED", "dim"),
    "deprecated": ("CANCELLED", "fixed"),
    "archived": ("ARCHIVED", "off"),
    None: ("NO DATA", "dashed"),
}

GATES = {"python": "PY", "c": "C", "c++": "CPP", "javascript": "JS", "typescript": "TS", "shell": "SH", "lua": "LUA"}
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
WORD_RE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
YEAR_ICONS = {"passed": "✅", "current": "🛫", "upcoming": "⬜"}


@dataclass
class Project:
    owner: str
    name: str
    url: str
    description: str
    pushed_at: str
    language: str | None
    studio: bool
    meta: RepoMeta

    @property
    def visible(self) -> bool:
        return self.meta.has_version and self.meta.has_status

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


def load_projects(data: dict, config: dict) -> list[Project]:
    studio = config["sources"].get("studio")
    return [
        Project(
            owner=repo["owner"],
            name=repo["name"],
            url=repo["url"],
            description=repo["description"],
            pushed_at=repo["pushed_at"] or "",
            language=repo["language"],
            studio=repo["owner"] == studio,
            meta=read_repo(repo["files"], archived=repo["archived"]),
        )
        for repo in data["repositories"]
    ]


def board_order(projects: list[Project]) -> list[Project]:
    """Visible projects, most recently pushed first."""
    shown = [p for p in projects if p.visible]
    shown.sort(key=lambda p: p.name.lower())
    shown.sort(key=lambda p: p.pushed_at, reverse=True)
    return shown


def flight_code(project: Project, overrides: dict) -> str:
    """Acronym of the project name (a leading all-caps word is kept whole), else its first 4 letters."""
    if project.name in overrides:
        return str(overrides[project.name])
    source = project.meta.header.name if project.meta.header else project.name
    words = WORD_RE.findall(source)
    if len(words) >= 2:
        first = words[0] if words[0].isupper() and len(words[0]) > 1 else words[0][0]
        code = first + "".join(w[0] for w in words[1:])
    else:
        code = (words[0] if words else source)[:4]
    return code.upper()[:5]


def gate(project: Project) -> str:
    lead = project.meta.header or (project.meta.tools[0] if project.meta.tools else None)
    language = (lead.get("language") if lead else None) or project.language or ""
    return GATES.get(language.lower(), language[:3].upper() or "—")


def push_date(pushed_at: str) -> str:
    """2026-07-24T10:00:00Z -> 24 JUL 26 (no locale involved)."""
    if len(pushed_at) < 10:
        return "—"
    year, month, day = pushed_at[:10].split("-")
    return f"{day} {MONTHS[int(month) - 1]} {year[2:]}"


def truncate(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


# ---------------------------------------------------------------------------
# Departures board
# ---------------------------------------------------------------------------

WIDTH = 960
HEAD, COLS, ROW, FOOT = 78, 30, 44, 18
CHAR = 9.0  # Approximate width of a 15px monospace character


def led(cx: float, cy: float, color: str, behavior: str, glow: bool) -> str:
    out = []
    if glow and behavior not in ("off", "dashed"):
        halo = f'<circle cx="{cx}" cy="{cy}" r="9" fill="{color}" opacity="0.28" filter="url(#glow)">'
        if behavior in ("slow", "fast"):
            dur = "2s" if behavior == "slow" else "0.8s"
            halo += f'<animate attributeName="opacity" values="0.28;0.04;0.28" dur="{dur}" repeatCount="indefinite"/>'
        halo += "</circle>"
        out.append(halo)
    if behavior == "off":
        out.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="none" stroke="{color}" stroke-width="1.5"/>')
    elif behavior == "dashed":
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="5" fill="none" stroke="{color}" stroke-width="1.5" stroke-dasharray="2 2"/>'
        )
    else:
        opacity = ' opacity="0.45"' if behavior == "dim" else ""
        anim = ""
        if behavior in ("slow", "fast"):
            dur = "2s" if behavior == "slow" else "0.8s"
            anim = f'<animate attributeName="opacity" values="1;0.2;1" dur="{dur}" repeatCount="indefinite"/>'
        elif behavior == "pulse":
            anim = '<animate attributeName="r" values="5;6.5;5" dur="1.6s" repeatCount="indefinite"/>'
        out.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{color}"{opacity}>{anim}</circle>')
    return "".join(out)


def board_row(index: int, project: Project, codes: dict, theme: dict) -> str:
    top = HEAD + COLS + index * ROW
    cy = top + ROW / 2
    base = cy + 5
    remark, behavior = REMARKS[project.meta.state]
    color = theme["status"][project.meta.state or "unknown"]
    glow = theme["glow"]
    out = []

    delay = 0.12 * index
    out.append(f'<g><animate attributeName="opacity" values="0;0;1" keyTimes="0;{delay / (delay + 0.5):.3f};1" '
               f'dur="{delay + 0.5:.2f}s" fill="freeze"/>')
    if index % 2:
        out.append(f'<rect x="24" y="{top}" width="{WIDTH - 48}" height="{ROW}" fill="{theme["tile"]}" opacity="0.35"/>')
    out.append(f'<line x1="24" y1="{top}" x2="{WIDTH - 24}" y2="{top}" stroke="{theme["grid"]}"/>')

    # FLIGHT: split-flap tile
    out.append(f'<rect x="24" y="{top + 7}" width="88" height="30" rx="4" fill="{theme["tile"]}"/>')
    out.append(f'<line x1="24" y1="{cy}" x2="112" y2="{cy}" stroke="{theme["bg"]}" stroke-opacity="0.7"/>')
    out.append(f'<text x="68" y="{base}" text-anchor="middle" font-size="15" font-weight="700" letter-spacing="1" '
               f'fill="{theme["cyan"]}">{escape(flight_code(project, codes))}</text>')

    # DESTINATION, kit size, Studio tag
    name = truncate(project.name, 24)
    out.append(f'<text x="128" y="{base}" font-size="15" fill="{theme["text"]}">{escape(name)}</text>')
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

    # VERSION, GATE, LAST PUSH
    version = truncate(project.meta.version or "—", 10)
    out.append(f'<text x="480" y="{base}" font-size="15" fill="{theme["teal"]}">{escape(version)}</text>')
    out.append(f'<text x="590" y="{base}" font-size="15" fill="{theme["text"]}">{escape(gate(project))}</text>')
    out.append(f'<text x="652" y="{base}" font-size="15" fill="{theme["muted"]}">{push_date(project.pushed_at)}</text>')

    # REMARK: split-flap tile with the status LED
    out.append(f'<rect x="776" y="{top + 7}" width="160" height="30" rx="4" fill="{theme["tile"]}"/>')
    out.append(f'<line x1="776" y1="{cy}" x2="936" y2="{cy}" stroke="{theme["bg"]}" stroke-opacity="0.7"/>')
    out.append(led(793, cy, color, behavior, glow))
    out.append(f'<text x="808" y="{base - 0.5}" font-size="14" font-weight="700" letter-spacing="1" '
               f'fill="{color}">{remark}</text>')
    out.append("</g>")
    return "".join(out)


def board_svg(projects: list[Project], config: dict, mode: str) -> str:
    theme = config["theme"][mode]
    codes = config.get("codes", {})
    height = HEAD + COLS + ROW * len(projects) + FOOT
    glow = theme["glow"]
    glow_attr = ' filter="url(#glow)"' if glow else ""
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
        f'role="img" aria-labelledby="title">',
        f'<title id="title">Departures board: {len(projects)} projects with version, language, last push and status'
        f"</title>",
        "<style>text{font-family:ui-monospace,'JetBrains Mono','Fira Code',Menlo,Consolas,monospace}</style>",
        "<defs>",
        '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
        f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" '
        f'stroke="{theme["grid"]}" stroke-width="1" opacity="{0.45 if glow else 0.8}"/></pattern>',
        '<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">'
        '<rect width="4" height="1" fill="#000" opacity="0.18"/></pattern>',
        f'<linearGradient id="neon" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{theme["orange"]}"/>'
        f'<stop offset="0.5" stop-color="{theme["pink"]}"/><stop offset="1" stop-color="{theme["cyan"]}"/>'
        f"</linearGradient>",
        f'<clipPath id="frame"><rect width="{WIDTH}" height="{height}" rx="16"/></clipPath>',
        "</defs>",
        '<g clip-path="url(#frame)">',
        f'<rect width="{WIDTH}" height="{height}" fill="{theme["bg"]}"/>',
        f'<rect width="{WIDTH}" height="{height}" fill="url(#grid)"/>',
    ]
    if glow:
        out.append(f'<rect width="{WIDTH}" height="{height}" fill="url(#scan)"/>')

    # Header
    out.append(f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
               f'fill="{theme["orange"]}"{glow_attr}>DEPARTURES</text>')
    out.append(f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">'
               f"JARBIN CONTROL · FLIGHT INFORMATION</text>")
    out.append(f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
               f'fill="{theme["pink"]}">{len(projects)} FLIGHTS</text>')
    out.append(f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
               f'fill="{theme["muted"]}">SYNCED FROM VERSION · STATUS · BADGES</text>')
    out.append(f'<rect x="24" y="{HEAD - 4}" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow_attr}/>')

    # Column headers
    y = HEAD + 20
    for x, label in ((24, "FLIGHT"), (128, "DESTINATION"), (480, "VERSION"), (590, "GATE"), (652, "LAST PUSH"),
                     (776, "REMARK")):
        out.append(f'<text x="{x}" y="{y}" font-size="10" letter-spacing="2" fill="{theme["muted"]}">{label}</text>')

    for index, project in enumerate(projects):
        out.append(board_row(index, project, codes, theme))

    out.append("</g>")
    out.append(f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="16" fill="none" '
               f'stroke="{theme["grid"]}"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# README
# ---------------------------------------------------------------------------

def epitech_line(config: dict) -> str:
    epitech = config["epitech"]
    years = []
    for year in epitech["years"]:
        label = f"{year['name']} {YEAR_ICONS[year['state']]}"
        years.append(f"**{label}**" if year["state"] == "current" else label)
    return f"🎓 **{epitech['program']}** · " + " · ".join(years)


def flights_line(projects: list[Project], codes: dict) -> str:
    links = [f"[`{flight_code(p, codes)}` {p.name}]({p.url})" for p in projects]
    return "**Flights:** " + " · ".join(links)


def render_readme(template: str, replacements: dict[str, str]) -> tuple[str, list[str]]:
    missing = []
    for marker, value in replacements.items():
        tag = f"<!-- GENERATED:{marker} -->"
        if tag not in template:
            missing.append(marker)
        template = template.replace(tag, value)
    header = "<!-- Generated by scripts/render.py from README_template.md: edit the template, not this file. -->\n"
    return header + template, missing


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------

def lint(projects: list[Project]) -> tuple[str, str]:
    """Plain text for stdout and Markdown for the job summary. Never fails the run."""
    rows, lines = [], []
    for project in projects:
        hidden = []
        if not project.meta.has_version:
            hidden.append("VERSION")
        if not project.meta.has_status:
            hidden.append("STATUS")
        if not hidden and not project.meta.issues:
            continue
        shown = "❌ hidden (no " + " / ".join(hidden) + ")" if hidden else "✅"
        issues = "; ".join(project.meta.issues) or "—"
        rows.append(f"| {project.full_name} | {shown} | {issues} |")
        lines.append(f"- {project.full_name}: {'hidden, ' if hidden else ''}{issues}")
    visible = sum(p.visible for p in projects)
    title = f"{visible} of {len(projects)} repositories shown, {len(rows)} with warnings"
    text = "\n".join([f"Lint: {title}", *lines])
    markdown = "\n".join(["## Profile lint", "", title, ""])
    if rows:
        markdown += "\n".join(["| Repository | Shown | Issues |", "|---|---|---|", *rows]) + "\n"
    return text, markdown


def main() -> int:
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    data = json.loads(DATA.read_text(encoding="utf-8"))
    projects = load_projects(data, config)
    shown = board_order(projects)
    codes = config.get("codes", {})

    changed = []
    for mode in ("dark", "light"):
        path = ASSETS / f"board-{mode}.svg"
        if write_if_changed(path, board_svg(shown, config, mode)):
            changed.append(path.relative_to(ROOT))

    readme, missing = render_readme(
        TEMPLATE.read_text(encoding="utf-8"),
        {"EPITECH": epitech_line(config), "FLIGHTS": flights_line(shown, codes)},
    )
    for marker in missing:
        print(f"warning: README_template.md has no <!-- GENERATED:{marker} --> marker", file=sys.stderr)
    if write_if_changed(README, readme):
        changed.append(README.relative_to(ROOT))

    text, markdown = lint(projects)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(markdown)
    print("changed: " + (", ".join(map(str, changed)) or "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
