# Versioning

Every repo of mine uses the same rule.

1. A new project starts at **0.1.0**.
2. Each release bumps by **0.0.1** unless I say otherwise.
3. Minor and patch never go past 9. They roll over: **3.2.9 → 3.3.0**, **3.9.9 → 4.0.0**. There is never a 3.2.10.
4. "Bump minor" means the next X.Y.0 (3.2.4 → 3.3.0); "bump major" means the next X.0.0. An exact version can always be given instead.
5. Tags keep the repo's existing style (`v1.2.3` or `1.2.3`); new repos use `v`.
6. Old versions that already broke the rule move to the next rollover: 1.2.14 → 1.3.0, 0.10 → 1.0.0.

## Releasing

Each repo has **Actions → Version bump → Run workflow**. Leave the defaults for a normal +0.0.1 release, or pick minor/major, or type an exact version.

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
