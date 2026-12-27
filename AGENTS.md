# Shared GitHub defaults

This repository serves other repositories. A change here can affect projects that have no corresponding file of their own.

## Choose the right scope

- Check [STANDARDS.md](STANDARDS.md) before adding a default. Keep project commands and product rules in the consuming repository, not in shared issue forms or contribution guidance.
- `templates/AGENTS.md` is a starting point to adapt, not an inherited file. This root file applies only to work here.
- Keep `scripts/audit_standards.py` read only. An unreadable or truncated tree is not proof of a missing file. Preserve the distinction between local, inherited, unknown and exempt results.
- Use synthetic fixtures. Keep private inventories and local exemption files out of commits and public CI logs.

## Check changes

Run `python3 tests/test_audit_standards.py` and `python3 tests/test_version.py` from the root. For an inheritance change, cover both a local override and a repository relying on the default.

Treat the inputs and outputs of `.github/workflows/version-bump.yml` as a public interface. Check [VERSIONING.md](VERSIONING.md) and `scripts/version.py` together. Do not dispatch a release to test version arithmetic.
