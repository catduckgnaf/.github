# Versioning

Every repo of mine uses the same rule for its stable three-part releases (X.Y.Z). Where a repo holds several separately versioned parts, such as plugins, it applies to each part's own version.

1. A new project starts at **0.1.0**.
2. Each release moves to the next number, normally patch + 1 (**1.7.1 → 1.7.2**), unless I say otherwise.
3. Every component stays a single digit. After 9 it carries: **1.7.9 → 1.8.0**, **1.9.9 → 2.0.0**. There is never a 1.7.10.
4. "Bump minor" means the next X.Y.0 (3.2.4 → 3.3.0); "bump major" means the next X.0.0. An exact version can always be given instead.
5. Tags keep the repo's existing style (`v1.2.3` or `1.2.3`); new repos use `v`.
6. Old versions that already broke the rule move to the next rollover: 1.7.19 or 1.7.20 → 1.8.0, 0.10 → 1.0.0. Never downgrade, and never renumber or retag something already published. Do not publish a release only to fix its number.
7. When no higher single-digit version is left (after 9.9.9), ask me for the number. `version.py` does not stop there; it would print 10.0.0.
8. More work on a version that has not shipped yet gets no extra bump. Change every place that states the version together.

## What this does not cover

- **Betas and other prereleases.** They keep the repo's established beta convention, and the beta counter may have several digits: `1.8.0-beta.9` → `1.8.0-beta.10`. `version.py next` ignores prerelease tags.
- **Date-based versions** such as `2026.12.1`, and third-party versions. Do not run the workflow on a date-versioned repo.

## Releasing

Each repo has **Actions → Version bump → Run workflow**. Leave the defaults for a normal release, or pick minor/major, or type an exact version.

It calls `.github/workflows/version-bump.yml` here, which:

- finds the newest version tag and computes the next version with `scripts/version.py`;
- rewrites version files it knows (`custom_components/*/manifest.json`, `package.json`, `pyproject.toml`, `VERSION`, Home Assistant add-on `config.yaml`/`config.json`) and commits `Release vX.Y.Z`;
- tags, creates the GitHub release with generated notes, and dispatches the repo's own release workflows on the new tag.

On a branch that requires PR reviews, the commit cannot be pushed. Bump the files in a PR first, merge it, and run the workflow; it sees the files already match and only tags.

## Locally

```
python scripts/version.py next                 # uses git tags in the current repo
python scripts/version.py next --bump minor
python scripts/version.py apply 1.0.2          # rewrite version files
```
