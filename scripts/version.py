#!/usr/bin/env python3
"""Catduck versioning rule.

New repos start at 0.1.0. A release bumps the patch number by one (0.0.1)
unless told otherwise. Minor and patch never pass 9: they roll over like
digits, so 3.2.9 -> 3.3.0 and 3.9.9 -> 4.0.0. There is never a 3.2.10.

Subcommands:
  next   [--bump patch|minor|major] [--version X.Y.Z]   print the next tag info
  apply  VERSION                                        rewrite version files, print changed paths
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys

FIRST = (0, 1, 0)
TAG_RE = re.compile(r"^(v?)(\d+)\.(\d+)(?:\.(\d+))?$")
EXACT_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def bump(cur: tuple[int, int, int], kind: str) -> tuple[int, int, int]:
    major, minor, patch = cur
    # Legacy versions that already broke the rule (0.10, 1.2.14) move to the
    # next rollover boundary instead of carrying the bad number forward.
    if minor > 9:
        return (major + 1, 0, 0)
    if patch > 9 and kind == "patch":
        kind = "minor"
    if kind == "major":
        return (major + 1, 0, 0)
    if kind == "minor":
        minor, patch = minor + 1, 0
    elif kind == "patch":
        patch += 1
    else:
        raise ValueError(f"unknown bump {kind!r}")
    if patch > 9:
        minor, patch = minor + 1, 0
    if minor > 9:
        major, minor = major + 1, 0
    return (major, minor, patch)


def latest_tag(tags: list[str]) -> tuple[str, tuple[int, int, int]] | None:
    best = None
    for t in tags:
        m = TAG_RE.match(t.strip())
        if not m:
            continue
        ver = (int(m[2]), int(m[3]), int(m[4] or 0))
        if best is None or ver > best[1]:
            best = (m[1], ver, t.strip())
    return None if best is None else (best[2], best[1], best[0])


def compute(tags: list[str], kind: str = "patch", exact: str = "") -> dict:
    found = latest_tag(tags)
    prefix = found[2] if found else "v"
    current = found[1] if found else None
    if exact:
        m = EXACT_RE.match(exact.strip())
        if not m:
            raise SystemExit(f"version must look like X.Y.Z, got {exact!r}")
        new = (int(m[1]), int(m[2]), int(m[3]))
        if current is not None and new <= current:
            raise SystemExit(f"{exact} is not newer than {'.'.join(map(str, current))}")
    elif current is None:
        new = FIRST
    else:
        new = bump(current, kind)
    version = ".".join(map(str, new))
    return {
        "previous": found[0] if found else "",
        "version": version,
        "tag": f"{prefix}{version}",
    }


# --- version files -----------------------------------------------------------

def _sub_once(path: str, pattern: str, repl: str, flags: int = 0) -> bool:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    new, n = re.subn(pattern, repl, text, count=1, flags=flags)
    if n and new != text:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
        return True
    return False


def _json_has_version(path: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            return isinstance(json.load(fh).get("version"), str)
    except (OSError, ValueError, AttributeError):
        return False


def apply(version: str, root: str = ".") -> list[str]:
    changed: list[str] = []
    q = re.escape

    def j(path):
        return os.path.join(root, path)

    # Home Assistant integrations and root package.json: top-level "version".
    targets = sorted(glob.glob(j("custom_components/*/manifest.json")))
    if os.path.isfile(j("package.json")):
        targets.append(j("package.json"))
    for path in targets:
        if _json_has_version(path) and _sub_once(
            path, r'("version"\s*:\s*")[^"]*(")', rf"\g<1>{version}\g<2>"
        ):
            changed.append(path)

    # pyproject.toml: version inside [project] or [tool.poetry], unless dynamic.
    py = j("pyproject.toml")
    if os.path.isfile(py):
        with open(py, encoding="utf-8") as fh:
            text = fh.read()
        out, section, done = [], None, False
        for line in text.splitlines(keepends=True):
            s = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
            if s:
                section = s[1].strip()
            elif not done and section in ("project", "tool.poetry"):
                m = re.match(r'^(\s*version\s*=\s*["\'])[^"\']*(["\'].*)$', line, re.S)
                if m:
                    new_line = f"{m[1]}{version}{m[2]}"
                    done = True
                    if new_line != line:
                        line = new_line
                        changed.append(py)
            out.append(line)
        if py in changed:
            with open(py, "w", encoding="utf-8", newline="") as fh:
                fh.write("".join(out))

    # Plain VERSION file.
    vf = j("VERSION")
    if os.path.isfile(vf):
        with open(vf, encoding="utf-8") as fh:
            old = fh.read()
        if old.strip() != version:
            with open(vf, "w", encoding="utf-8", newline="") as fh:
                fh.write(version + ("\n" if old.endswith("\n") or not old else ""))
            changed.append(vf)

    # Home Assistant add-ons: config.yaml/json with slug + version, root or one level down.
    for path in sorted(glob.glob(j("config.yaml")) + glob.glob(j("*/config.yaml"))):
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if re.search(r"^slug:", text, re.M) and _sub_once(
            path, r'^(version:\s*["\']?)[^"\'\n]*(["\']?\s*)$', rf"\g<1>{version}\g<2>", re.M
        ):
            changed.append(path)
    for path in sorted(glob.glob(j("config.json")) + glob.glob(j("*/config.json"))):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "slug" in data and _sub_once(
            path, r'("version"\s*:\s*")[^"]*(")', rf"\g<1>{version}\g<2>"
        ):
            changed.append(path)

    return [os.path.relpath(p, root).replace(os.sep, "/") for p in changed]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("next")
    n.add_argument("--bump", default="patch", choices=["patch", "minor", "major"])
    n.add_argument("--version", default="")
    n.add_argument("--tags", help="newline-separated tags (default: git tag --list)")
    a = sub.add_parser("apply")
    a.add_argument("version")
    a.add_argument("--root", default=".")
    args = ap.parse_args(argv)

    if args.cmd == "next":
        tags = (
            args.tags.splitlines()
            if args.tags is not None
            else subprocess.run(["git", "tag", "--list"], capture_output=True, text=True, check=True).stdout.splitlines()
        )
        for k, v in compute(tags, args.bump, args.version).items():
            print(f"{k}={v}")
    else:
        for p in apply(args.version, args.root):
            print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
