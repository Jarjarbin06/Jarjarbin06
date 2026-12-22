"""Fetch the public repositories of the configured owners and write generated/data.json.

One GraphQL query per owner (and per page of 100 repositories) reads the repository fields,
the VERSION, STATUS, BADGES and DEPENDS files, the languages, open issues and pull requests,
the CI state of the default branch, every release (or tag) and the profile owner's commits of
the last year at once. One more query reads the profile owner's contribution calendar and
latest public contributions.

PyPI needs no token: the packages are found from the repositories (a package named after a
repository, or after a kit tool as <repository>-<tool>, whose project URLs point to one of the
owners), from [pypi] user and from [pypi] packages, then each package's JSON API gives its
version history.

Commit times are reduced to a weekday x hour grid (in the configured timezone) before they
are written, so data.json never stores individual commits.

Token: GH_TOKEN, then GITHUB_TOKEN, then `gh auth token`. Locally:
    envchain github python3 scripts/fetch.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from files import write_if_changed
from metadata import read_repo

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "profile.toml"
OUTPUT = ROOT / "generated" / "data.json"
FILES = ("VERSION", "STATUS", "BADGES", "DEPENDS")
RELEASES = 100  # Releases (or tags) kept per repository, newest first: in practice, all of them
EVENTS = 30  # Latest contributions kept for the radio log

QUERY = """
query($login: String!, $after: String, $author: CommitAuthor, $since: GitTimestamp) {
  repositoryOwner(login: $login) {
    repositories(first: 100, after: $after, privacy: PUBLIC, orderBy: {field: NAME, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        url
        description
        isFork
        isArchived
        isPrivate
        pushedAt
        owner { login }
        primaryLanguage { name }
        version: object(expression: "HEAD:VERSION") { ... on Blob { text } }
        status: object(expression: "HEAD:STATUS") { ... on Blob { text } }
        badges: object(expression: "HEAD:BADGES") { ... on Blob { text } }
        depends: object(expression: "HEAD:DEPENDS") { ... on Blob { text } }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
        issues(states: OPEN) { totalCount }
        pullRequests(states: OPEN) { totalCount }
        releases(first: 100, orderBy: {field: CREATED_AT, direction: DESC}) {
          nodes { tagName publishedAt createdAt isDraft }
        }
        refs(refPrefix: "refs/tags/", first: 100, orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) {
          nodes {
            name
            target {
              ... on Commit { committedDate }
              ... on Tag { target { ... on Commit { committedDate } } }
            }
          }
        }
        defaultBranchRef {
          target {
            ... on Commit {
              statusCheckRollup { state }
              history(first: 100, author: $author, since: $since) { nodes { oid authoredDate } }
            }
          }
        }
      }
    }
  }
}
"""

CONTRIBUTIONS_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
      commitContributionsByRepository(maxRepositories: 10) {
        repository { nameWithOwner isPrivate }
        contributions(first: 5, orderBy: {field: OCCURRED_AT, direction: DESC}) { nodes { occurredAt commitCount } }
      }
      pullRequestContributions(first: 10, orderBy: {direction: DESC}) {
        nodes { occurredAt pullRequest { title number merged repository { nameWithOwner isPrivate } } }
      }
      issueContributions(first: 10, orderBy: {direction: DESC}) {
        nodes { occurredAt issue { title number repository { nameWithOwner isPrivate } } }
      }
      repositoryContributions(first: 10, orderBy: {direction: DESC}) {
        nodes { occurredAt repository { nameWithOwner isPrivate } }
      }
    }
  }
}
"""

PYPI_JSON = "https://pypi.org/pypi/{}/json"
PYPI_RPC = "https://pypi.org/pypi"

USER_QUERY = "query($login: String!) { user(login: $login) { id } }"

# GitHub's quartile names, as the 0-4 intensity of a calendar cell
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def github_token() -> str | None:
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None
    return result.stdout.strip() or None


def graphql(query: str, variables: dict, token: str) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-sync",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GraphQL request failed: HTTP {error.code} {error.reason}") from error
    if payload.get("errors"):
        messages = "; ".join(e.get("message", "?") for e in payload["errors"])
        raise RuntimeError(f"GraphQL errors: {messages}")
    return payload["data"]


def fetch_owner(login: str, token: str, author: str | None = None, since: str | None = None) -> list[dict]:
    nodes, after = [], None
    variables = {"login": login, "author": {"id": author} if author else None, "since": since}
    while True:
        data = graphql(QUERY, {**variables, "after": after}, token)
        owner = data["repositoryOwner"]
        if owner is None:
            raise RuntimeError(f"owner '{login}' not found")
        page = owner["repositories"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        after = page["pageInfo"]["endCursor"]


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------

def head_commit(node: dict) -> dict:
    return ((node.get("defaultBranchRef") or {}).get("target")) or {}


def releases(node: dict) -> list[list[str]]:
    """[[tag, YYYY-MM-DD], ...], newest first: published releases, else tags."""
    out = []
    for release in (node.get("releases") or {}).get("nodes") or []:
        if release.get("isDraft"):
            continue
        when = release.get("publishedAt") or release.get("createdAt")
        if when:
            out.append([release["tagName"], when[:10]])
    if out:
        return out[:RELEASES]
    for tag in (node.get("refs") or {}).get("nodes") or []:
        target = tag.get("target") or {}
        when = target.get("committedDate") or (target.get("target") or {}).get("committedDate")
        if when:
            out.append([tag["name"], when[:10]])
    out.sort(key=lambda item: item[1], reverse=True)
    return out[:RELEASES]


def normalize(node: dict) -> dict:
    languages = [[edge["node"]["name"], edge["node"].get("color"), edge["size"]]
                 for edge in (node.get("languages") or {}).get("edges") or []]
    return {
        "owner": node["owner"]["login"],
        "name": node["name"],
        "url": node["url"],
        "description": node["description"] or "",
        "archived": node["isArchived"],
        "pushed_at": node["pushedAt"],
        "language": (node["primaryLanguage"] or {}).get("name"),
        "files": {name: (node.get(name.lower()) or {}).get("text") for name in FILES},
        "languages": languages,
        "open_issues": (node.get("issues") or {}).get("totalCount", 0),
        "open_prs": (node.get("pullRequests") or {}).get("totalCount", 0),
        "ci": (head_commit(node).get("statusCheckRollup") or {}).get("state"),
        "releases": releases(node),
    }


def kept(nodes_by_owner: dict[str, list[dict]], ignore: list[str]) -> list[dict]:
    """The public non-fork repositories each owner owns, minus the ignored ones."""
    return [node for login, nodes in nodes_by_owner.items() for node in nodes
            if node["owner"]["login"] == login and not node["isFork"] and not node["isPrivate"]
            and node["name"] not in ignore]


def commit_clock(nodes: list[dict], zone: str) -> dict:
    """{"timezone", "commits", "grid": 7 rows (Sunday first) x 24 hours} from the commits of the kept repositories."""
    tz = ZoneInfo(zone)
    grid = [[0] * 24 for _ in range(7)]
    seen = set()
    for node in nodes:
        for commit in (head_commit(node).get("history") or {}).get("nodes") or []:
            if commit["oid"] in seen:
                continue
            seen.add(commit["oid"])
            moment = datetime.fromisoformat(commit["authoredDate"].replace("Z", "+00:00")).astimezone(tz)
            grid[moment.isoweekday() % 7][moment.hour] += 1
    return {"timezone": zone, "commits": len(seen), "grid": grid}


def build_snapshot(nodes_by_owner: dict[str, list[dict]], ignore: list[str]) -> dict:
    repositories = [normalize(node) for node in kept(nodes_by_owner, ignore)]
    repositories.sort(key=lambda r: (r["owner"].lower(), r["name"].lower()))
    return {"owners": list(nodes_by_owner), "repositories": repositories}


# ---------------------------------------------------------------------------
# Contributions
# ---------------------------------------------------------------------------

def public(repository: dict | None, hidden: set[str]) -> str | None:
    """nameWithOwner of a public repository that is not hidden from the profile, else None."""
    if not repository or repository.get("isPrivate"):
        return None
    name = repository["nameWithOwner"]
    return None if name.lower() in hidden else name


def radio_events(collection: dict, snapshot: list[dict], hidden: set[str]) -> list[list[str]]:
    """[[YYYY-MM-DD, kind, repository, text], ...], newest first; private repositories never appear."""
    events = []
    for entry in collection.get("commitContributionsByRepository") or []:
        repo = public(entry.get("repository"), hidden)
        if repo:
            for day in entry["contributions"]["nodes"]:
                count = day["commitCount"]
                events.append([day["occurredAt"][:10], "PUSH", repo, f"{count} commit{'' if count == 1 else 's'}"])
    for node in (collection.get("pullRequestContributions") or {}).get("nodes") or []:
        pull = node["pullRequest"]
        repo = public(pull.get("repository"), hidden)
        if repo:
            kind = "MERGE" if pull.get("merged") else "PR"
            events.append([node["occurredAt"][:10], kind, repo, f"#{pull['number']} {pull['title']}"])
    for node in (collection.get("issueContributions") or {}).get("nodes") or []:
        issue = node["issue"]
        repo = public(issue.get("repository"), hidden)
        if repo:
            events.append([node["occurredAt"][:10], "ISSUE", repo, f"#{issue['number']} {issue['title']}"])
    for node in (collection.get("repositoryContributions") or {}).get("nodes") or []:
        repo = public(node.get("repository"), hidden)
        if repo:
            events.append([node["occurredAt"][:10], "NEW", repo, "repository created"])
    for repository in snapshot:
        for tag, when in repository.get("releases", []):
            events.append([when, "RELEASE", f"{repository['owner']}/{repository['name']}", tag])
    events.sort(key=lambda event: (event[0], event[1], event[2], event[3]), reverse=True)
    return events[:EVENTS]


def fetch_contributions(login: str, token: str) -> dict:
    """{"total", "days": [[date, count, level], ...], "collection": raw latest contributions}."""
    user = graphql(CONTRIBUTIONS_QUERY, {"login": login}, token)["user"]
    if user is None:
        raise RuntimeError(f"user '{login}' not found")
    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    days = [[day["date"], day["contributionCount"], LEVELS.get(day["contributionLevel"], 0)]
            for week in calendar["weeks"] for day in week["contributionDays"]]
    return {"total": calendar["totalContributions"], "days": days, "collection": collection}


# ---------------------------------------------------------------------------
# PyPI
# ---------------------------------------------------------------------------

def http(request: urllib.request.Request | str) -> bytes | None:
    """Response body, or None on 404; any other failure raises RuntimeError."""
    if isinstance(request, str):
        request = urllib.request.Request(request, headers={"User-Agent": "profile-sync"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(f"{request.full_url}: HTTP {error.code} {error.reason}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"{request.full_url}: {error.reason}") from error


def normalize_package(name: str) -> str:
    """PEP 503 name: lowercase, runs of - _ . as one -."""
    return re.sub(r"[-_.]+", "-", name).lower()


def user_packages(user: str) -> list[str]:
    """Packages of a PyPI account, from the XML-RPC user_packages call (roles Owner and Maintainer)."""
    body = ('<?xml version="1.0"?><methodCall><methodName>user_packages</methodName><params><param><value>'
            f"<string>{user}</string></value></param></params></methodCall>").encode()
    request = urllib.request.Request(PYPI_RPC, data=body,
                                     headers={"Content-Type": "text/xml", "User-Agent": "profile-sync"})
    reply = (http(request) or b"").decode()
    return re.findall(r"<string>([^<]+)</string>", reply)[1::2]  # Pairs of (role, package)


def owned_by(info: dict, owners: list[str]) -> bool:
    """True when one of the package's URLs points to a repository or page of one of the owners."""
    urls = [*(info.get("project_urls") or {}).values(), info.get("home_page") or "", info.get("download_url") or ""]
    marks = [f"github.com/{o.lower()}/" for o in owners] + [f"{o.lower()}.github.io" for o in owners]
    return any(mark in (url or "").lower() + "/" for url in urls for mark in marks)


def kit_tools(repo: dict) -> list[str]:
    """Short names of the tools of a kit repository (Kit:Log -> Log), from its BADGES file."""
    meta = read_repo(repo.get("files", {}))
    return [tool.name.rsplit(":", 1)[-1] for tool in meta.tools] if meta.is_kit else []


def package_entry(data: dict, repository: str | None, component: str | None = None) -> dict:
    """{"name", "summary", "version", "url", "repository", "component", "releases": [[version, date, yanked]]}

    component: the kit tool the package ships on its own, None for a whole repository.
    """
    info = data["info"]
    releases = []
    for version, files in data.get("releases", {}).items():
        if not files:
            continue
        uploaded = min(f["upload_time_iso_8601"] for f in files)[:10]
        releases.append([version, uploaded, all(f.get("yanked") for f in files)])
    releases.sort(key=lambda r: (r[1], r[0]))
    return {"name": info["name"], "summary": info.get("summary") or "", "version": info["version"],
            "url": info.get("package_url") or f"https://pypi.org/project/{info['name']}/",
            "repository": repository, "component": component, "releases": releases}


def fetch_pypi(repositories: list[dict], config: dict) -> list[dict]:
    """Every package of the profile with its version history, latest release first."""
    settings = config.get("pypi", {})
    owners = config["sources"]["owners"]
    trusted = list(settings.get("packages", []))
    if settings.get("user"):
        trusted += user_packages(settings["user"])
    # name -> (repository, kit tool, needs the ownership check)
    candidates: dict[str, tuple[str | None, str | None, bool]] = {}
    for name in trusted:
        candidates.setdefault(normalize_package(name), (None, None, False))
    for repo in repositories:
        full = f"{repo['owner']}/{repo['name']}"
        names = [(repo["name"], None)] + [(f"{repo['name']}-{tool}", tool) for tool in kit_tools(repo)]
        for name, tool in names:
            key = normalize_package(name)
            check = candidates[key][2] if key in candidates else True
            candidates[key] = (full, tool, check)
    packages = []
    for name, (repository, component, check) in candidates.items():
        body = http(PYPI_JSON.format(name))
        if body is None:
            continue
        data = json.loads(body)
        if check and not owned_by(data["info"], owners):
            continue  # Same name as a repository, but someone else's package
        entry = package_entry(data, repository, component)
        if entry["releases"]:
            packages.append(entry)
    return order_packages(packages)


def order_packages(packages: list[dict]) -> list[dict]:
    """Families (a repository's package and its kit tools) by latest upload; in a family, the whole
    repository first, then its tools by latest upload."""
    families: dict[str, list[dict]] = {}
    for package in packages:
        families.setdefault(package.get("repository") or package["name"], []).append(package)
    for members in families.values():
        members.sort(key=lambda p: p["name"].lower())
        members.sort(key=lambda p: p["releases"][-1][1], reverse=True)
        members.sort(key=lambda p: p.get("component") is not None)
    ordered = sorted(families.values(), key=lambda m: m[0]["name"].lower())
    ordered.sort(key=lambda m: max(p["releases"][-1][1] for p in m), reverse=True)
    return [package for members in ordered for package in members]


def main() -> int:
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    sources = config["sources"]
    login = config["profile"]["name"]
    zone = config["profile"].get("timezone", "UTC")
    ignore = sources.get("ignore", [])
    token = github_token()
    if not token:
        print("No GitHub token: set GH_TOKEN (locally: envchain github python3 scripts/fetch.py)", file=sys.stderr)
        return 1
    since = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    try:
        user = graphql(USER_QUERY, {"login": login}, token)["user"]
        author = user["id"] if user else None
        nodes = {owner: fetch_owner(owner, token, author, since) for owner in sources["owners"]}
        contributions = fetch_contributions(login, token)
    except RuntimeError as error:
        print(f"fetch failed: {error}", file=sys.stderr)
        return 1
    snapshot = build_snapshot(nodes, ignore)
    hidden = {f"{owner}/{name}".lower() for owner in sources["owners"] for name in ignore}
    collection = contributions.pop("collection")
    snapshot["contributions"] = contributions
    snapshot["clock"] = commit_clock(kept(nodes, ignore), zone)
    snapshot["radio"] = radio_events(collection, snapshot["repositories"], hidden)
    try:
        snapshot["pypi"] = fetch_pypi(snapshot["repositories"], config)
    except RuntimeError as error:  # Keep the last known packages rather than dropping the panel
        print(f"PyPI fetch failed, keeping the previous packages: {error}", file=sys.stderr)
        if OUTPUT.exists():
            previous = json.loads(OUTPUT.read_text(encoding="utf-8")).get("pypi")
            if previous is not None:
                snapshot["pypi"] = previous
    content = json.dumps(snapshot, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    changed = write_if_changed(OUTPUT, content)
    print(f"{len(snapshot['repositories'])} repositories, data.json {'updated' if changed else 'unchanged'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
