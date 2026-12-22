"""Parsers and lint for the VERSION, STATUS and BADGES files of a repository.

The formats are defined in standards/status_and_versioning.md and standards/badges.md.
Parsers never raise: they return what they could read plus a list of issues for the lint.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import unquote

STATES = (
    "stable",
    "maintained",
    "development",
    "WIP",
    "testing",
    "experimental",
    "frozen",
    "deprecated",
    "archived",
)

VERSION_RE = re.compile(r"^v\d+\.\d+(\.\d+)?$")
DEPENDS_RE = re.compile(r"^[A-Za-z0-9._-]+(:\S.*)?$")
BADGE_RE = re.compile(r"!\[[^\]]*\]\((https://img\.shields\.io/badge/[^)\s]+)\)")


@dataclass(frozen=True)
class Badge:
    key: str
    value: str
    color: str


@dataclass
class Component:
    name: str
    badges: list[Badge] = field(default_factory=list)

    def get(self, key: str) -> str | None:
        """Value of the first badge with this key, if any."""
        for badge in self.badges:
            if badge.key == key:
                return badge.value
        return None


@dataclass
class RepoMeta:
    version: str | None = None
    state: str | None = None
    components: list[Component] = field(default_factory=list)
    header: Component | None = None  # Kit header line, or the only component of a simple project
    tools: list[Component] = field(default_factory=list)  # Tools of a kit, empty for a simple project
    depends: list[str] = field(default_factory=list)  # Raw DEPENDS entries, resolved by ecosystem.py
    has_version: bool = False
    has_status: bool = False
    has_badges: bool = False
    has_depends: bool = False
    issues: list[str] = field(default_factory=list)

    @property
    def is_kit(self) -> bool:
        return len(self.components) > 1


def _shields_part(part: str) -> str:
    """Decode one label/message/color part of a static shields.io badge path."""
    part = part.replace("__", "\0").replace("_", " ").replace("\0", "_")
    return unquote(part)


def parse_badge_url(url: str) -> Badge | None:
    """Read key, value and color from https://img.shields.io/badge/<key>-<value>-<color>?..."""
    path = url.split("/badge/", 1)[1].split("?", 1)[0]
    parts = [p.replace("\0", "-") for p in path.replace("--", "\0").split("-")]
    if len(parts) == 2:
        parts = ["", *parts]
    if len(parts) != 3:
        return None
    key, value, color = (_shields_part(p) for p in parts)
    return Badge(key=key, value=value, color=color)


def parse_version(text: str | None) -> tuple[str | None, list[str]]:
    if text is None:
        return None, ["VERSION is missing"]
    lines = [line.strip() for line in text.strip().splitlines()]
    if not lines or not lines[0]:
        return None, ["VERSION is empty"]
    issues = []
    if len(lines) > 1:
        issues.append("VERSION has more than one line")
    if not VERSION_RE.match(lines[0]):
        issues.append(f"VERSION '{lines[0]}' is not vX.Y or vX.Y.Z")
    return lines[0], issues


def parse_status(text: str | None) -> tuple[str | None, list[str]]:
    if text is None:
        return None, ["STATUS is missing"]
    if not text.strip():
        return None, ["STATUS is empty"]
    badges =[b for b in (parse_badge_url(u) for u in BADGE_RE.findall(text)) if b]
    if not badges:
        return None, ["STATUS has no shields.io badge"]
    issues = []
    if len(badges) > 1:
        issues.append("STATUS has more than one badge")
    badge = badges[0]
    if badge.key != "status":
        return None, issues + [f"STATUS badge key is '{badge.key}', expected 'status'"]
    for state in STATES:
        if badge.value.lower() == state.lower():
            if badge.value != state:
                issues.append(f"STATUS '{badge.value}' should be written '{state}'")
            return state, issues
    return None, issues + [f"STATUS '{badge.value}' is not an official state"]


def parse_badges(text: str | None) -> tuple[list[Component], list[str]]:
    """One line per component; the first badge of a line names it (project-<name>)."""
    if text is None:
        return [], ["BADGES is missing"]
    if not text.strip():
        return [], ["BADGES is empty"]
    components, issues = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        badges = []
        for url in BADGE_RE.findall(line):
            badge = parse_badge_url(url)
            if badge is None:
                issues.append(f"BADGES line {number}: unreadable badge {url}")
            else:
                badges.append(badge)
        if not badges:
            issues.append(f"BADGES line {number}: no shields.io badge")
            continue
        names = [b.value for b in badges if b.key == "project"]
        if not names:
            issues.append(f"BADGES line {number}: no project badge")
            continue
        if badges[0].key != "project":
            issues.append(f"BADGES line {number}: the project badge should come first")
        components.append(Component(name=names[0], badges=badges))
    seen = set()
    for component in components:
        if component.name in seen:
            issues.append(f"BADGES: component '{component.name}' is listed twice")
        seen.add(component.name)
    return components, issues


def parse_depends(text: str | None) -> tuple[list[str], list[str]]:
    """One internal dependency per line: <repo> or <repo>:<component>. Blank lines and # comments are skipped."""
    if text is None:
        return [], []
    entries, issues = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not DEPENDS_RE.match(line):
            issues.append(f"DEPENDS line {number}: '{line}' is not <repo> or <repo>:<component>")
        elif line in entries:
            issues.append(f"DEPENDS line {number}: '{line}' is listed twice")
        else:
            entries.append(line)
    return entries, issues


def split_kit(components: list[Component]) -> tuple[Component | None, list[Component]]:
    """Kit header = the line whose name prefixes every other line (Name, Name:Tool...).

    Without such a line every line is a tool. A single line is a simple project.
    """
    if len(components) == 1:
        return components[0], []
    for candidate in components:
        others = [c for c in components if c is not candidate]
        if all(c.name.startswith(candidate.name + ":") for c in others):
            return candidate, others
    return None, list(components)


def read_repo(files: dict[str, str | None], archived: bool = False) -> RepoMeta:
    """An empty file counts as missing (template repositories ship empty placeholders)."""
    meta = RepoMeta(
        has_version=bool((files.get("VERSION") or "").strip()),
        has_status=bool((files.get("STATUS") or "").strip()),
        has_badges=bool((files.get("BADGES") or "").strip()),
        has_depends=bool((files.get("DEPENDS") or "").strip()),
    )
    meta.version, issues = parse_version(files.get("VERSION"))
    meta.issues += issues
    meta.state, issues = parse_status(files.get("STATUS"))
    meta.issues += issues
    meta.components, issues = parse_badges(files.get("BADGES"))
    meta.issues += issues
    meta.header, meta.tools = split_kit(meta.components) if meta.components else (None, [])
    meta.depends, issues = parse_depends(files.get("DEPENDS"))
    meta.issues += issues
    if archived and meta.state not in (None, "archived"):
        meta.issues.append(f"repository is archived on GitHub but STATUS is '{meta.state}'")
    return meta
