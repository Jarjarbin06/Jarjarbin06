"""Project model built from generated/data.json, and the values every panel derives from it."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from metadata import Component, RepoMeta, read_repo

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

# Sections of the README, in order: key -> heading
SECTIONS = {"kits": "🧰 Kits", "games": "🎮 Games & Engines", "tools": "🔧 Tools"}

GATES = {"python": "PY", "c": "C", "c++": "CPP", "javascript": "JS", "typescript": "TS", "shell": "SH", "lua": "LUA"}
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
WORD_RE = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
DESCRIPTIVE_KEYS = ("type", "domain", "architecture", "quality")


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
    languages: list[tuple[str, str | None, int]] = field(default_factory=list)  # (name, color, bytes)
    open_issues: int = 0
    open_prs: int = 0
    ci: str | None = None  # Status check rollup of the default branch head: SUCCESS, FAILURE, PENDING...
    releases: list[tuple[str, str]] = field(default_factory=list)  # (tag, YYYY-MM-DD), newest first

    @property
    def visible(self) -> bool:
        return self.meta.has_version and self.meta.has_status

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def lead(self) -> Component | None:
        """Component that describes the whole project: kit line, single line, or first tool."""
        return self.meta.header or (self.meta.tools[0] if self.meta.tools else None)

    @property
    def remark(self) -> tuple[str, str]:
        return REMARKS[self.meta.state]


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
            languages=[(name, color, int(size)) for name, color, size in repo.get("languages", [])],
            open_issues=int(repo.get("open_issues", 0)),
            open_prs=int(repo.get("open_prs", 0)),
            ci=repo.get("ci"),
            releases=[(tag, when) for tag, when in repo.get("releases", [])],
        )
        for repo in data["repositories"]
    ]


def by_last_push(projects: list[Project]) -> list[Project]:
    """Visible projects, most recently pushed first (ties by name)."""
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
    lead = project.lead
    language = (lead.get("language") if lead else None) or project.language or ""
    return GATES.get(language.lower(), language[:3].upper() or "—")


def language_color(project: Project) -> str | None:
    """Color of the language badge of the lead component, from the BADGES standard."""
    lead = project.lead
    if lead:
        for badge in lead.badges:
            if badge.key == "language":
                return badge.color
    return None


def kit_tags(project: Project) -> list[tuple[str, str]]:
    """Descriptive tags (value, color) of the whole project.

    Kit line or single line: its own badges. Kit without a kit line: the badges every tool shares.
    """
    if project.meta.header:
        badges = project.meta.header.badges
    elif project.meta.tools:
        shared = set.intersection(*({(b.key, b.value) for b in t.badges} for t in project.meta.tools))
        badges = [b for b in project.meta.tools[0].badges if (b.key, b.value) in shared]
    else:
        badges = []
    return [(b.value, b.color) for b in badges if b.key in DESCRIPTIVE_KEYS]


def tool_label(project: Project, tool: Component) -> str:
    """Kit:Tool -> Tool when the kit has a kit line."""
    header = project.meta.header
    if header and tool.name.startswith(header.name + ":"):
        return tool.name[len(header.name) + 1:]
    return tool.name


def section_of(project: Project, overrides: dict) -> str:
    if project.name in overrides and overrides[project.name] in SECTIONS:
        return overrides[project.name]
    if project.meta.is_kit:
        return "kits"
    lead = project.lead
    if lead and lead.get("domain") in ("game", "engine"):
        return "games"
    return "tools"


def push_date(pushed_at: str) -> str:
    """2026-07-24T10:00:00Z -> 24 JUL 26 (no locale involved)."""
    if len(pushed_at) < 10:
        return "—"
    year, month, day = pushed_at[:10].split("-")
    return f"{day} {MONTHS[int(month) - 1]} {year[2:]}"


def days_since(pushed_at: str, today: date) -> int | None:
    if len(pushed_at) < 10:
        return None
    return (today - date.fromisoformat(pushed_at[:10])).days


# Radar rings: (upper bound in days, label). A project only moves when it crosses a ring,
# so the radar changes a few times a month instead of every day.
RINGS = ((1, "< 1D"), (7, "< 7D"), (30, "< 30D"), (90, "< 90D"), (None, "90D+"))


def ring(pushed_at: str, today: date) -> int:
    days = days_since(pushed_at, today)
    if days is None:
        return len(RINGS) - 1
    for index, (limit, _) in enumerate(RINGS):
        if limit is not None and days < limit:
            return index
    return len(RINGS) - 1
