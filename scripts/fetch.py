"""Fetch the public repositories of the configured owners and write generated/data.json.

One GraphQL query per owner (and per page of 100 repositories) reads the repository
fields and the VERSION, STATUS, BADGES and DEPENDS files at once. One more query reads
the contribution calendar of the profile owner over the last year.

Token: GH_TOKEN, then GITHUB_TOKEN, then `gh auth token`. Locally:
    envchain github python3 scripts/fetch.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

from files import write_if_changed

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "profile.toml"
OUTPUT = ROOT / "generated" / "data.json"
FILES = ("VERSION", "STATUS", "BADGES", "DEPENDS")

QUERY = """
query($login: String!, $after: String) {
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
    }
  }
}
"""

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
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GraphQL request failed: HTTP {error.code} {error.reason}") from error
    if payload.get("errors"):
        messages = "; ".join(e.get("message", "?") for e in payload["errors"])
        raise RuntimeError(f"GraphQL errors: {messages}")
    return payload["data"]


def fetch_owner(login: str, token: str) -> list[dict]:
    nodes, after = [], None
    while True:
        data = graphql(QUERY, {"login": login, "after": after}, token)
        owner = data["repositoryOwner"]
        if owner is None:
            raise RuntimeError(f"owner '{login}' not found")
        page = owner["repositories"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        after = page["pageInfo"]["endCursor"]


def fetch_contributions(login: str, token: str) -> dict:
    """{"total": n, "days": [[date, count, level], ...]}, oldest day first, weeks starting on Sunday."""
    user = graphql(CONTRIBUTIONS_QUERY, {"login": login}, token)["user"]
    if user is None:
        raise RuntimeError(f"user '{login}' not found")
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [[day["date"], day["contributionCount"], LEVELS.get(day["contributionLevel"], 0)]
            for week in calendar["weeks"] for day in week["contributionDays"]]
    return {"total": calendar["totalContributions"], "days": days}


def normalize(node: dict) -> dict:
    return {
        "owner": node["owner"]["login"],
        "name": node["name"],
        "url": node["url"],
        "description": node["description"] or "",
        "archived": node["isArchived"],
        "pushed_at": node["pushedAt"],
        "language": (node["primaryLanguage"] or {}).get("name"),
        "files": {name: (node.get(name.lower()) or {}).get("text") for name in FILES},
    }


def build_snapshot(nodes_by_owner: dict[str, list[dict]], ignore: list[str]) -> dict:
    """Keep the public non-fork repositories each owner owns, minus the ignored ones."""
    repositories = []
    for login, nodes in nodes_by_owner.items():
        for node in nodes:
            if node["owner"]["login"] != login or node["isFork"] or node["isPrivate"]:
                continue
            if node["name"] in ignore:
                continue
            repositories.append(normalize(node))
    repositories.sort(key=lambda r: (r["owner"].lower(), r["name"].lower()))
    return {"owners": list(nodes_by_owner), "repositories": repositories}


def main() -> int:
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    sources = config["sources"]
    token = github_token()
    if not token:
        print("No GitHub token: set GH_TOKEN (locally: envchain github python3 scripts/fetch.py)", file=sys.stderr)
        return 1
    try:
        nodes = {login: fetch_owner(login, token) for login in sources["owners"]}
        contributions = fetch_contributions(config["profile"]["name"], token)
    except RuntimeError as error:
        print(f"fetch failed: {error}", file=sys.stderr)
        return 1
    snapshot = build_snapshot(nodes, sources.get("ignore", []))
    snapshot["contributions"] = contributions
    content = json.dumps(snapshot, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    changed = write_if_changed(OUTPUT, content)
    print(f"{len(snapshot['repositories'])} repositories, data.json {'updated' if changed else 'unchanged'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
