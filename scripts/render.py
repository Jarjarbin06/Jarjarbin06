"""Render README.md and the SVG assets from profile.toml and generated/data.json.

The output is deterministic for a given day: the only input besides the files is today's date,
which decides whether the banner emblem is lit. Files are only rewritten when their content changes,
and cards of projects that left the profile are deleted. The lint report goes to stdout and, in
GitHub Actions, to the job summary.

Usage: python3 scripts/render.py   (no network: run scripts/fetch.py first to refresh data.json)
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path

from banner import banner_svg
from board import board_svg
from briefing import briefing_svg
from cards import card_or_rack
from cargo import cargo_svg
from clock import clock_svg
from contributions import contributions_svg
from ecosystem import ecosystem_svg, usage
from extra import extra_markdown, extra_panels
from files import write_if_changed
from flightplan import flightplan_svg
from fuel import fuel_svg
from health import health_svg
from holding import holding_svg
from markup import picture
from offduty import offduty_svg
from projects import SECTIONS, Project, by_last_push, load_projects, section_of
from radar import radar_svg
from radio import radio_svg
from standards import standards_pages, standards_panels
from strips import link_svg, plural, section_svg, slug

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "profile.toml"
DATA = ROOT / "generated" / "data.json"
TEMPLATE = ROOT / "README_template.md"
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
CARDS = ASSETS / "cards"
SECTION_STRIPS = ASSETS / "sections"
LINK_BUTTONS = ASSETS / "links"
EXTRA_CONFIG = ROOT / "extra.toml"
EXTRA = ROOT / "EXTRA.md"
EXTRA_ASSETS = ASSETS / "extra"
STANDARDS_CONFIG = ROOT / "standards.toml"
STANDARDS = ROOT / "standards"
STANDARDS_ASSETS = ASSETS / "standards"
MODES = ("dark", "light")


# ---------------------------------------------------------------------------
# README
# ---------------------------------------------------------------------------

def section_groups(projects: list[Project], overrides: dict) -> list[tuple[str, str, list[Project], str]]:
    """(key, title, members, counts) for every non-empty README section, in order."""
    groups = []
    for key, heading in SECTIONS.items():
        members = [p for p in projects if section_of(p, overrides) == key]
        if not members:
            continue
        title = heading.split(" ", 1)[1]  # Drop the emoji: the strip draws its own marker
        if key == "kits":
            counts = f"{plural(len(members), 'KIT')} · {plural(sum(len(p.meta.tools) for p in members), 'TOOL')}"
        else:
            counts = plural(len(members), "PROJECT")
        groups.append((key, title, members, counts))
    return groups


def sections_markdown(projects: list[Project], overrides: dict) -> str:
    """One block per non-empty section: its header strip, then full-width racks for kits or two cards per row."""
    blocks = []
    for key, title, members, counts in section_groups(projects, overrides):
        items = [picture(f"assets/sections/{key}", f"{title}: {counts.lower()}", "100%")]
        for project in members:
            width = "100%" if project.meta.is_kit else "49%"
            alt = f"{project.name}: {project.description or 'no description'}"
            items.append(f'<a href="{project.url}">{picture(f"assets/cards/{project.name}", alt, width)}</a>')
        blocks.append('<p align="center">\n' + "\n".join(items) + "\n</p>")
    return "\n\n".join(blocks)


def ecosystem_markdown(has_map: bool) -> str:
    if not has_map:
        return ""
    alt = "Ecosystem map: which repositories and kit components each project uses, from the DEPENDS files"
    return picture("assets/ecosystem", alt, "100%") + "\n"


def contributions_markdown(has_log: bool) -> str:
    if not has_log:
        return ""
    alt = "Contribution logbook: GitHub contributions per day, month and weekday over the last year"
    return picture("assets/contributions", alt, "100%") + "\n"


def panel_markdown(name: str, alt: str, present: bool) -> str:
    """A full-width panel, or nothing when it has nothing to show."""
    return picture(f"assets/{name}", alt, "100%") + "\n" if present else ""


def pair_markdown(panels: list[tuple[str, str, bool]]) -> str:
    """Half-width panels side by side; the ones with nothing to show are left out."""
    items = [picture(f"assets/{name}", alt, "49%") for name, alt, present in panels if present]
    return '<p align="center">\n' + "\n".join(items) + "\n</p>\n" if items else ""


def links_markdown(config: dict) -> str:
    """Link buttons, three per row; each one is its own image inside its own link."""
    items = []
    for link in config.get("links", []):
        alt = f"{link['label']}: {link.get('note', '')}"
        path = "assets/links/" + slug(link["label"])
        items.append(f'<a href="{link["href"]}">{picture(path, alt, "32%")}</a>')
    return '<p align="center">\n' + "\n".join(items) + "\n</p>" if items else ""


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
# Assets
# ---------------------------------------------------------------------------

def sync_cards(files: dict[str, str], folder: Path = CARDS) -> list[Path]:
    """Write the files of a generated folder (cards, section strips, link buttons) and delete the stale ones."""
    changed = [folder / name for name, content in sorted(files.items()) if write_if_changed(folder / name, content)]
    if folder.exists():
        for stale in sorted(folder.glob("*.svg")):
            if stale.name not in files:
                stale.unlink()
                changed.append(stale)
    return changed


def sync_panel(name: str, variants: dict[str, str | None], folder: Path = ASSETS) -> list[Path]:
    """Write assets/<name>-<mode>.svg, or delete it when the panel has nothing to show."""
    changed = []
    for mode, svg in variants.items():
        path = folder / f"{name}-{mode}.svg"
        if svg is not None:
            if write_if_changed(path, svg):
                changed.append(path)
        elif path.exists():
            path.unlink()
            changed.append(path)
    return changed


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------

def lint(projects: list[Project], extra: dict[str, list[str]] | None = None) -> tuple[str, str]:
    """Plain text for stdout and Markdown for the job summary. Never fails the run.

    extra: issues found across repositories (DEPENDS resolution), by full name.
    """
    extra = extra or {}
    rows, lines = [], []
    for project in projects:
        hidden = []
        if not project.meta.has_version:
            hidden.append("VERSION")
        if not project.meta.has_status:
            hidden.append("STATUS")
        found = project.meta.issues + extra.get(project.full_name, [])
        if not hidden and not found:
            continue
        shown = "❌ hidden (no " + " / ".join(hidden) + ")" if hidden else "✅"
        issues = "; ".join(found) or "—"
        rows.append(f"| {project.full_name} | {shown} | {issues} |")
        lines.append(f"- {project.full_name}: {'hidden, ' if hidden else ''}{issues}")
    visible = sum(p.visible for p in projects)
    title = f"{visible} of {len(projects)} repositories shown, {len(rows)} with warnings"
    text = "\n".join([f"Lint: {title}", *lines])
    markdown = "\n".join(["## Profile lint", "", title, ""])
    if rows:
        markdown += "\n".join(["| Repository | Shown | Issues |", "|---|---|---|", *rows]) + "\n"
    return text, markdown


def main(today: date | None = None) -> int:
    today = today or datetime.now(timezone.utc).date()
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    data = json.loads(DATA.read_text(encoding="utf-8"))
    projects = load_projects(data, config)
    shown = by_last_push(projects)
    overrides = config.get("sections", {})

    changed: list[Path] = []
    changed += sync_panel("banner", {m: banner_svg(shown, config, m, today) for m in MODES})
    changed += sync_panel("briefing", {m: briefing_svg(config, m) if config.get("briefing") else None for m in MODES})
    changed += sync_panel("board", {m: board_svg(shown, config, m) for m in MODES})
    changed += sync_panel("radar", {m: radar_svg(shown, config, m, today) for m in MODES})
    logs = {m: contributions_svg(data.get("contributions"), config, m) for m in MODES}
    changed += sync_panel("contributions", logs)
    changed += sync_panel("offduty", {m: offduty_svg(config, m) if config.get("offduty") else None for m in MODES})
    maps = {m: ecosystem_svg(projects, config, m) for m in MODES}
    changed += sync_panel("ecosystem", {m: svg for m, (svg, _) in maps.items()})
    depends_issues = maps[MODES[0]][1]
    # Panels fed by the extended fetch: absent until data.json carries the commit clock
    extended = "clock" in data
    warnings = sum(1 for line in lint(projects, depends_issues)[0].splitlines()[1:])
    panels = {
        "health": {m: health_svg(projects, warnings, config, m) for m in MODES},
        "fuel": {m: fuel_svg(shown, config, m) if extended else None for m in MODES},
        "holding": {m: holding_svg(shown, config, m) if extended else None for m in MODES},
        "clock": {m: clock_svg(data.get("clock"), config, m) for m in MODES},
        "flightplan": {m: flightplan_svg(projects, config, m, today) for m in MODES},
        "radio": {m: radio_svg(data.get("radio"), config, m) for m in MODES},
        "cargo": {m: cargo_svg(data.get("pypi"), projects, config, m) for m in MODES},
    }
    for name, variants in panels.items():
        changed += sync_panel(name, variants)
    present = {name: variants[MODES[0]] is not None for name, variants in panels.items()}
    used = usage(projects)
    cards = {f"{p.name}-{mode}.svg": card_or_rack(p, config, mode, used.get(p.full_name))
             for p in shown for mode in MODES}
    changed += sync_cards(cards)
    strips = {f"{key}-{mode}.svg": section_svg(title, counts, mode, config)
              for key, title, _, counts in section_groups(shown, overrides) for mode in MODES}
    changed += sync_cards(strips, SECTION_STRIPS)
    buttons = {f"{slug(link['label'])}-{mode}.svg": link_svg(link, index, mode, config)
               for index, link in enumerate(config.get("links", [])) for mode in MODES}
    changed += sync_cards(buttons, LINK_BUTTONS)

    readme, missing = render_readme(
        TEMPLATE.read_text(encoding="utf-8"),
        {
            "SECTIONS": sections_markdown(shown, overrides),
            "FLEET": pair_markdown([
                ("health", "Fleet health: STATUS of the listed projects and standard files of every repository",
                 present["health"]),
                ("fuel", "Fuel mix: code of the listed projects by language", present["fuel"]),
            ]),
            "CONTRIBUTIONS": contributions_markdown(logs[MODES[0]] is not None),
            "OPERATIONS": pair_markdown([
                ("clock", "Shift clock: commits of the last year by weekday and hour", present["clock"]),
                ("holding", "Holding pattern: projects with failing CI, open issues or open pull requests",
                 present["holding"]),
            ]),
            "FLIGHTPLAN": panel_markdown("flightplan", "Flight plan: every release of every repository, on a timeline and in a full release log",
                                         present["flightplan"]),
            "CARGO": panel_markdown("cargo", "Cargo manifest: Python packages on PyPI, latest versions and every "
                                    "version", present["cargo"]),
            "RADIO": panel_markdown("radio", "Radio log: the latest public contributions", present["radio"]),
            "ECOSYSTEM": ecosystem_markdown(maps[MODES[0]][0] is not None),
            "LINKS": links_markdown(config),
        },
    )
    for marker in missing:
        print(f"warning: README_template.md has no <!-- GENERATED:{marker} --> marker", file=sys.stderr)
    if write_if_changed(README, readme):
        changed.append(README)

    if EXTRA_CONFIG.exists():
        extra = tomllib.loads(EXTRA_CONFIG.read_text(encoding="utf-8"))
        changed += sync_cards(extra_panels(config, extra), EXTRA_ASSETS)
        if write_if_changed(EXTRA, extra_markdown(extra)):
            changed.append(EXTRA)

    if STANDARDS_CONFIG.exists():
        standards = tomllib.loads(STANDARDS_CONFIG.read_text(encoding="utf-8"))
        changed += sync_cards(standards_panels(config, standards), STANDARDS_ASSETS)
        for name, markdown in standards_pages(standards).items():
            if write_if_changed(STANDARDS / name, markdown):
                changed.append(STANDARDS / name)

    text, markdown = lint(projects, depends_issues)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(markdown)
    print("changed: " + (", ".join(str(p.relative_to(ROOT)) for p in changed) or "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
