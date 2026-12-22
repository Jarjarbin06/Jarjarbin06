"""Ecosystem map from the DEPENDS files: who uses which repository or kit component.

Repositories are boxes placed in columns by depth: repositories that use nothing internal on the
left, their users further right. A box lists the components other repositories depend on.
Pulses run along each link from the provider to its user.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from projects import Project, flight_code, tool_label
from svg import document, esc, fade_in, glow, led, truncate

WIDTH = 960
HEAD, MARGIN, BOX_W, BOX_HEAD, ROW_H, GAP = 92, 24, 230, 36, 26, 18
PULSE = 2.4  # Seconds for a pulse to cross a link


@dataclass
class Box:
    key: str  # owner/name, or "?<entry>" for an unknown target
    label: str
    project: Project | None
    rows: list[str] = field(default_factory=list)  # Component names, in first-use order
    layer: int = 0
    x: float = 0
    y: float = 0

    @property
    def known(self) -> bool:
        return self.project is not None

    @property
    def height(self) -> float:
        return BOX_HEAD + ROW_H * len(self.rows) + (6 if self.rows else 0)

    def anchor(self, row: str | None) -> float:
        """Vertical position of the header, or of a component row."""
        if row is None:
            return self.y + BOX_HEAD / 2
        return self.y + BOX_HEAD + ROW_H * self.rows.index(row) + ROW_H / 2


@dataclass
class Link:
    source: Box
    target: Box
    row: str | None  # Component of the target, None for the whole repository


def find_component(target: Project, name: str) -> str | None:
    names = [c.name for c in target.meta.components]
    if name in names:
        return name
    header = target.meta.header
    if header and f"{header.name}:{name}" in names:  # Short form: jarbin-toolkit:Console
        return f"{header.name}:{name}"
    return None


def resolve(projects: list[Project]) -> tuple[dict[str, Box], list[Link], dict[str, list[str]]]:
    """Boxes, links and lint issues (by full name) from the DEPENDS of the visible projects."""
    by_name = {}
    for project in sorted(projects, key=lambda p: p.full_name.lower()):
        by_name.setdefault(project.name.lower(), project)
    boxes: dict[str, Box] = {}
    links: list[Link] = []
    issues: dict[str, list[str]] = {}

    def box_for(project: Project) -> Box:
        if project.full_name not in boxes:
            boxes[project.full_name] = Box(project.full_name, project.name, project)
        return boxes[project.full_name]

    for project in projects:
        if not project.visible or not project.meta.depends:
            continue
        for entry in project.meta.depends:
            repo, _, component = entry.partition(":")
            target = by_name.get(repo.lower())
            problem = None
            row = None
            if target is project:
                issues.setdefault(project.full_name, []).append(f"DEPENDS: '{entry}' points to the repository itself")
                continue
            if target is None:
                problem = f"DEPENDS: unknown repository '{repo}' (only repositories of the profile)"
            elif component:
                row = find_component(target, component)
                if row is None:
                    problem = f"DEPENDS: {target.name} has no component '{component}'"
            if problem:
                issues.setdefault(project.full_name, []).append(problem)
                key = f"?{entry}"
                boxes.setdefault(key, Box(key, entry, None))
                links.append(Link(box_for(project), boxes[key], None))
                continue
            if not target.visible:
                issues.setdefault(project.full_name, []).append(f"DEPENDS: '{entry}' is hidden from the profile")
            target_box = box_for(target)
            if row and row not in target_box.rows:
                target_box.rows.append(row)
            links.append(Link(box_for(project), target_box, row))
    return boxes, links, issues


def usage(projects: list[Project]) -> dict[str, dict[str | None, int]]:
    """full name -> {component (None for the whole repository): number of projects using it}.

    The None entry counts every project that uses the repository or any of its components.
    """
    _, links, _ = resolve(projects)
    users: dict[str, dict[str | None, set[str]]] = {}
    for link in links:
        if not link.target.known:
            continue
        entry = users.setdefault(link.target.key, {})
        entry.setdefault(None, set()).add(link.source.key)
        if link.row:
            entry.setdefault(link.row, set()).add(link.source.key)
    return {key: {row: len(sources) for row, sources in rows.items()} for key, rows in users.items()}


def assign_layers(boxes: dict[str, Box], links: list[Link]) -> list[str]:
    """Layer = 1 + deepest dependency; returns the cycles found (a cycle edge is ignored)."""
    uses: dict[str, list[str]] = {key: [] for key in boxes}
    for link in links:
        if link.target.key not in uses[link.source.key]:
            uses[link.source.key].append(link.target.key)
    layers: dict[str, int] = {}
    cycles: list[str] = []

    def visit(key: str, path: list[str]) -> int:
        if key in layers:
            return layers[key]
        depth = 0
        for target in uses[key]:
            if target in path:
                cycles.append(" -> ".join([*path[path.index(target):], target]))
                continue
            depth = max(depth, 1 + visit(target, [*path, target]))
        layers[key] = depth
        return depth

    for key in sorted(boxes):
        visit(key, [key])
    for key, box in boxes.items():
        box.layer = layers[key]
    return cycles


def place(boxes: dict[str, Box]) -> float:
    """Set box positions; returns the panel height."""
    columns: dict[int, list[Box]] = {}
    for box in sorted(boxes.values(), key=lambda b: b.label.lower()):
        columns.setdefault(box.layer, []).append(box)
    count = max(columns) + 1 if columns else 1
    step = (WIDTH - 2 * MARGIN - BOX_W) / (count - 1) if count > 1 else 0
    heights = {layer: sum(b.height for b in column) + GAP * (len(column) - 1) for layer, column in columns.items()}
    tallest = max(heights.values(), default=0)
    for layer, column in columns.items():
        x = MARGIN + layer * step if count > 1 else (WIDTH - BOX_W) / 2
        y = HEAD + (tallest - heights[layer]) / 2
        for box in column:
            box.x, box.y = x, y
            y += box.height + GAP
    return HEAD + tallest + 24


def draw_box(box: Box, codes: dict, theme: dict, delay: float) -> str:
    project = box.project
    visible = bool(project and project.visible)
    stroke = theme["grid"] if visible else theme["muted"]
    dash = "" if visible else ' stroke-dasharray="4 3"'
    text = theme["text"] if visible else theme["muted"]
    out = [f"<g>{fade_in(delay)}",
           f'<rect x="{box.x:.1f}" y="{box.y:.1f}" width="{BOX_W}" height="{box.height}" rx="6" '
           f'fill="{theme["tile"]}" stroke="{stroke}"{dash}/>']
    cy = box.y + BOX_HEAD / 2
    if project:
        color = theme["status"][project.meta.state or "unknown"] if visible else theme["muted"]
        out.append(led(round(box.x + 16, 1), round(cy, 1), color, "fixed" if visible else "off", theme, r=4))
        out.append(f'<text x="{box.x + 30:.1f}" y="{cy + 4.5:.1f}" font-size="12" font-weight="700" '
                   f'fill="{theme["cyan"] if visible else theme["muted"]}">{esc(flight_code(project, codes))}</text>')
        out.append(f'<text x="{box.x + 80:.1f}" y="{cy + 4.5:.1f}" font-size="13" fill="{text}">'
                   f"{esc(truncate(project.name, 16))}</text>")
    else:
        out.append(f'<text x="{box.x + 14:.1f}" y="{cy + 4.5:.1f}" font-size="12" fill="{text}">'
                   f"? {esc(truncate(box.label, 24))}</text>")
    for row in box.rows:
        ry = box.anchor(row)
        label = tool_label(project, next(c for c in project.meta.components if c.name == row)) if project else row
        out.append(f'<circle cx="{box.x + 18:.1f}" cy="{ry:.1f}" r="2.5" fill="{theme["teal"]}"/>')
        out.append(f'<text x="{box.x + 30:.1f}" y="{ry + 4:.1f}" font-size="12" fill="{text}">'
                   f"{esc(truncate(label, 22))}</text>")
    out.append("</g>")
    return "".join(out)


def draw_link(index: int, link: Link, theme: dict) -> str:
    x1, y1 = link.source.x, link.source.anchor(None)
    x2, y2 = link.target.x + BOX_W, link.target.anchor(link.row)
    bend = max(40.0, (x1 - x2) / 2)
    path = f"M{x1:.1f} {y1:.1f}C{x1 - bend:.1f} {y1:.1f} {x2 + bend:.1f} {y2:.1f} {x2:.1f} {y2:.1f}"
    begin = (index * 0.37) % PULSE
    color = theme["cyan"] if link.target.known and link.target.project.visible else theme["muted"]
    return (f'<path d="{path}" fill="none" stroke="{theme["teal"]}" stroke-opacity="0.45" stroke-width="1.5"/>'
            f'<circle r="2.8" fill="{color}"{glow(theme)}>'
            f'<animateMotion path="{path}" keyPoints="1;0" keyTimes="0;1" calcMode="linear" dur="{PULSE}s" '
            f'begin="{begin:.2f}s" repeatCount="indefinite"/></circle>')


def ecosystem_svg(projects: list[Project], config: dict, mode: str) -> tuple[str | None, dict[str, list[str]]]:
    """The map (None without any DEPENDS link) and the lint issues by repository full name."""
    theme = config["theme"][mode]
    boxes, links, issues = resolve(projects)
    if not links:
        return None, issues
    for cycle in assign_layers(boxes, links):
        source = cycle.split(" -> ")[0]
        issues.setdefault(source, []).append(f"DEPENDS: cycle {cycle}")
    height = place(boxes)
    codes = config.get("codes", {})
    body = [
        f'<text x="28" y="44" font-size="26" font-weight="800" letter-spacing="6" '
        f'fill="{theme["orange"]}"{glow(theme)}>ECOSYSTEM</text>',
        f'<text x="30" y="64" font-size="11" letter-spacing="3" fill="{theme["teal"]}">DEPENDS · WHO USES WHAT</text>',
        f'<text x="{WIDTH - 28}" y="44" text-anchor="end" font-size="13" font-weight="700" letter-spacing="3" '
        f'fill="{theme["pink"]}">{len(links)} LINKS</text>',
        f'<text x="{WIDTH - 28}" y="64" text-anchor="end" font-size="10" letter-spacing="2" '
        f'fill="{theme["muted"]}">PROVIDERS ← USERS</text>',
        f'<rect x="24" y="74" width="{WIDTH - 48}" height="2" rx="1" fill="url(#neon)"{glow(theme)}/>',
    ]
    body += [draw_link(i, link, theme) for i, link in enumerate(links)]
    ordered = sorted(boxes.values(), key=lambda b: (b.layer, b.y))
    body += [draw_box(box, codes, theme, 0.08 * i) for i, box in enumerate(ordered)]
    title = f"Ecosystem map: {len(boxes)} repositories, {len(links)} dependency links"
    return document(WIDTH, int(height), title, body, theme), issues
