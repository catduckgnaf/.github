#!/usr/bin/env python3
"""Read-only drift report for the standards in STANDARDS.md.

Sends only GET requests through the GitHub CLI, prints to standard output and
writes nothing. Private repositories are left out unless --include-private.
Exit codes: 0 report printed, 1 --strict found drift or unknowns, 2 error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote

OWNER = "catduckgnaf"
DECLARED = ("mirror", "generated-docs", "backup")
TOPIC_PREFIX = "standards-exempt-"
DRIFT = ("missing", "off")

# GitHub looks for community files in these three places.
_DIR = r"(?:\.github/|docs/)?"
# check -> (pattern for lowercased paths, can be inherited from OWNER/.github)
FILE_CHECKS = {
    "readme": (rf"{_DIR}readme(\.[a-z]+)?", False),
    "license": (r"(licen[sc]e|copying)([.-][a-z0-9.-]+)?", False),
    "agents": (r"agents\.md", False),
    "version-bump": (r"\.github/workflows/version-bump\.ya?ml", False),
    "contributing": (rf"{_DIR}contributing(\.[a-z]+)?", True),
    "security": (rf"{_DIR}security\.md", True),
    "support": (rf"{_DIR}support(\.[a-z]+)?", True),
    "issue-templates": (
        rf"\.github/issue_template/[^/]+\.(md|ya?ml)|{_DIR}issue_template(\.[a-z]+)?", True),
    "pr-template": (
        rf"{_DIR}pull_request_template(\.[a-z]+|/[^/]+\.(md|txt))?", True),
}
SETTING = "delete-branch-on-merge"


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def gh_get(path: str):
    """The only network access in this file. Always a GET."""
    try:
        r = subprocess.run(["gh", "api", "--method", "GET", path],
                           capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise ApiError("the GitHub CLI (gh) is not installed") from None
    except subprocess.TimeoutExpired:
        raise ApiError("request timed out") from None
    if r.returncode:
        m = re.search(r"\(HTTP (\d+)\)", r.stderr)
        status = int(m[1]) if m else None
        raise ApiError(f"HTTP {status}" if status else "request failed", status)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise ApiError("response was not JSON") from None


def list_repos(owner: str, get, include_private: bool = False) -> list[dict]:
    # users/OWNER/repos returns public repositories only.
    base = "user/repos?affiliation=owner" if include_private else f"users/{owner}/repos?type=owner"
    repos, page = [], 1
    while True:
        batch = get(f"{base}&per_page=100&page={page}")
        repos += [r for r in batch if r["owner"]["login"].lower() == owner.lower()]
        if len(batch) < 100:
            return sorted(repos, key=lambda r: r["name"].lower())
        page += 1


def read_tree(owner: str, repo: dict, get) -> tuple[set[str], bool]:
    """Return (lowercased file paths, whether the list is complete)."""
    ref = quote(repo["default_branch"], safe="")
    tree = get(f"repos/{owner}/{repo['name']}/git/trees/{ref}?recursive=1")
    files = {e["path"].lower() for e in tree["tree"] if e["type"] == "blob"}
    return files, not tree.get("truncated", False)


def has(check: str, files: set[str]) -> bool:
    pattern = re.compile(FILE_CHECKS[check][0])
    return any(pattern.fullmatch(f) for f in files)


def read_defaults(owner: str, get) -> dict[str, bool | None]:
    """For each inheritable check: True, False, or None when it cannot be known."""
    names = [c for c, (_, inheritable) in FILE_CHECKS.items() if inheritable]
    try:
        repo = get(f"repos/{owner}/.github")
    except ApiError as e:
        # Defaults need a public .github repository, so a 404 means there are none.
        return dict.fromkeys(names, False if e.status == 404 else None)
    if repo.get("private"):
        return dict.fromkeys(names, False)
    try:
        files, complete = read_tree(owner, repo, get)
    except ApiError:
        return dict.fromkeys(names, None)
    return {c: True if has(c, files) else (False if complete else None) for c in names}


def exemption(repo: dict, declared: dict[str, str]) -> str | None:
    if repo.get("archived"):
        return "archived"
    if repo.get("fork"):
        return "fork"
    if repo.get("mirror_url"):
        return "mirror"
    for kind in DECLARED:
        if TOPIC_PREFIX + kind in (repo.get("topics") or []):
            return kind
    return declared.get(repo["name"].lower())


def file_state(check: str, files: set[str], complete: bool, defaults: dict) -> str:
    if has(check, files):
        return "local"
    if not complete:
        return "unknown"
    if not FILE_CHECKS[check][1]:
        return "missing"
    return {True: "inherited", False: "missing", None: "unknown"}[defaults[check]]


def audit_repo(owner: str, repo: dict, defaults: dict, declared: dict, get) -> dict:
    out = {"name": repo["name"], "exempt": exemption(repo, declared), "checks": {}, "notes": []}
    if out["exempt"]:
        return out
    try:
        files, complete = read_tree(owner, repo, get)
        if not complete:
            out["notes"].append("file list was truncated")
        for check in FILE_CHECKS:
            out["checks"][check] = file_state(check, files, complete, defaults)
    except ApiError as e:
        out["notes"].append(f"files: {e}")
        out["checks"] = dict.fromkeys(FILE_CHECKS, "unknown")
    # The setting is missing from list results, and hidden without enough access.
    value = repo.get("delete_branch_on_merge")
    if value is None:
        try:
            value = get(f"repos/{owner}/{repo['name']}").get("delete_branch_on_merge")
        except ApiError as e:
            out["notes"].append(f"settings: {e}")
    out["checks"][SETTING] = {True: "on", False: "off"}.get(value, "unknown")
    return out


def load_config(path: str | None) -> dict[str, str]:
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            exempt = json.load(fh)["exempt"]
        bad = sorted({str(v) for v in exempt.values() if v not in DECLARED})
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise AuditError(f"cannot read --config: {type(e).__name__}") from None
    if bad:
        raise AuditError(f"unknown exemption {', '.join(bad)}; use {', '.join(DECLARED)}")
    return {k.lower(): v for k, v in exempt.items()}


class AuditError(Exception):
    """A usage or access error: message on stderr, exit code 2."""


def render(results: list[dict]) -> str:
    lines = []
    for r in results:
        if r["exempt"]:
            lines.append(f"{r['name']}: exempt ({r['exempt']})")
            continue
        lines.append(f"{r['name']}:")
        for state in ("missing", "off", "unknown", "inherited", "local", "on"):
            names = [c for c, s in r["checks"].items() if s == state]
            if names:
                lines.append(f"  {state}: {', '.join(names)}")
        lines += [f"  note: {n}" for n in r["notes"]]
    audited = [r for r in results if not r["exempt"]]
    drift = sum(any(s in DRIFT for s in r["checks"].values()) for r in audited)
    unknown = sum("unknown" in r["checks"].values() for r in audited)
    lines.append(f"\n{len(audited)} audited, {drift} with drift, {unknown} with unknowns, "
                 f"{len(results) - len(audited)} exempt")
    return "\n".join(lines)


def run(args, get) -> int:
    if args.include_private and os.environ.get("GITHUB_ACTIONS"):
        raise AuditError("--include-private is refused in GitHub Actions: logs can be public")
    declared = load_config(args.config)
    try:
        if args.repo:
            repos = [get(f"repos/{args.owner}/{name}") for name in args.repo]
        else:
            repos = list_repos(args.owner, get, args.include_private)
    except ApiError as e:
        raise AuditError(f"cannot read repositories: {e}") from None
    if not args.include_private:
        public = [r for r in repos if not r.get("private")]
        if len(public) < len(repos):
            print(f"{len(repos) - len(public)} private skipped; see --include-private",
                  file=sys.stderr)
        repos = public
    defaults = read_defaults(args.owner, get)
    results = [audit_repo(args.owner, r, defaults, declared, get) for r in repos]
    print(json.dumps(results, indent=2) if args.json else render(results))
    states = [s for r in results for s in r["checks"].values()]
    return int(args.strict and any(s in DRIFT or s == "unknown" for s in states))


def main(argv: list[str] | None = None, get=gh_get) -> int:
    ap = argparse.ArgumentParser(description="Read-only repository standards report")
    ap.add_argument("--owner", default=OWNER)
    ap.add_argument("--repo", action="append", help="repository name, repeatable (default: all)")
    ap.add_argument("--config", help="local JSON file with exemptions; do not commit it")
    ap.add_argument("--include-private", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 on drift or unknown")
    try:
        return run(ap.parse_args(argv), get)
    except AuditError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
