# Repository standards

What a maintained catduckgnaf repository should have, and where each piece comes from. A repository's own rules win over these defaults.

| Check | Source | Notes |
|---|---|---|
| `readme` | Local only | What the project is and how to use it |
| `license` | Local only | GitHub does not inherit licenses. Choosing one is the owner's decision, so a gap is only reported |
| `agents` | Local only | Start from [templates/AGENTS.md](templates/AGENTS.md) and [templates/CLAUDE.md](templates/CLAUDE.md) |
| `version-bump` | Local only | Workflow that calls the shared one, see [VERSIONING.md](VERSIONING.md) |
| `contributing`, `security`, `support` | Local or inherited | Defaults are in this repository |
| `issue-templates`, `pr-template` | Local or inherited | Any local issue template or issue template config replaces the whole default set |
| `delete-branch-on-merge` | Repository setting | Visible only to accounts with enough access |

There is no default code of conduct, because it would need a reporting contact, and no default funding file.

## One job per file

- `README.md`: what the project is and how to use it.
- `CONTRIBUTING.md`: how a change is made, checked and reviewed.
- `AGENTS.md`: the project's invariants, code placement, commands and map, for coding agents.
- `CLAUDE.md`: one line that points to `AGENTS.md`.
- Issues or a queue file: what is open and what is next.

The separation is inspired by [rizagp/inferzero](https://github.com/rizagp/inferzero). An `AGENTS.md` must be written for its own project, so it is a template here and not a default.

## Drift report

`scripts/audit_standards.py` needs Python 3 and a signed-in `gh`. It sends only GET requests, prints to standard output and changes nothing.

```
python scripts/audit_standards.py                    # public repositories
python scripts/audit_standards.py --repo NAME        # one repository, repeatable
python scripts/audit_standards.py --json
python scripts/audit_standards.py --strict           # exit 1 on drift or unknown
```

| State | Meaning |
|---|---|
| `local` | The repository has its own file |
| `inherited` | No local file; GitHub uses the default from this repository |
| `missing` | Neither exists |
| `on`, `off` | Repository setting |
| `unknown` | Could not be determined, for example no access or a truncated file list. Never treat it as a pass |

`missing` and `off` are drift. `local` means the file exists, not that its content is good.

### Exemptions

Archived repositories, forks and GitHub mirrors are detected and exempt. GitHub cannot identify a manually pushed mirror, generated docs or a backup, so declare those in one of two ways:

- a repository topic: `standards-exempt-mirror`, `standards-exempt-generated-docs` or `standards-exempt-backup`;
- a local file passed with `--config`:

```json
{"exempt": {"example-repo": "generated-docs"}}
```

### Private repositories

They are left out unless you pass `--include-private`, which is refused in GitHub Actions because logs here are public. Do not commit or paste that output. `standards.local.json` is ignored by git for use as the local file.
