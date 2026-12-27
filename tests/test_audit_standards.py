import contextlib, io, json, os, sys, tempfile
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import audit_standards as a

DEFAULTS = ["CONTRIBUTING.md", "SECURITY.md", "SUPPORT.md",
            ".github/PULL_REQUEST_TEMPLATE.md", ".github/ISSUE_TEMPLATE/bug.yml"]
INHERITABLE = ["contributing", "security", "support", "issue-templates", "pr-template"]


def repo(name, **kw):
    return {"name": name, "owner": {"login": "me"}, "default_branch": "main", "private": False,
            "fork": False, "archived": False, "mirror_url": None, "topics": [],
            "delete_branch_on_merge": True, **kw}


def tree(paths, truncated=False):
    return {"tree": [{"path": p, "type": "blob"} for p in paths], "truncated": truncated}


def api(repos, trees):
    """Fake GET. Records each path; an ApiError value is raised."""
    def get(path):
        get.calls.append(path)
        if path.startswith(("users/", "user/")):
            page = int(path.rsplit("page=", 1)[1])
            found = [r for r in repos if path.startswith("user/") or not r["private"]]
            return found[(page - 1) * 100:page * 100]
        parts = path.split("/")
        if "/git/trees/" in path:
            value = trees[parts[2]]
        else:
            value = next((r for r in repos if r["name"] == parts[2]), a.ApiError("HTTP 404", 404))
        if isinstance(value, Exception):
            raise value
        return value
    get.calls = []
    return get


def cli(argv, get, env=None):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, env or {}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        if env is None:
            os.environ.pop("GITHUB_ACTIONS", None)
        code = a.main(["--owner", "me", *argv], get=get)
    return code, out.getvalue(), err.getvalue()


def checks(get, name, *argv):
    code, out, _ = cli(["--json", *argv], get)
    assert code == 0
    return next(r for r in json.loads(out) if r["name"] == name)


def test_local_inherited_missing():
    get = api([repo(".github"), repo("app")],
              {".github": tree(DEFAULTS), "app": tree(["README.md", "docs/contributing.md"])})
    c = checks(get, "app")["checks"]
    assert c["readme"] == c["contributing"] == "local"
    assert c["security"] == c["support"] == c["issue-templates"] == c["pr-template"] == "inherited"
    # Never inherited, whatever the defaults repository holds.
    assert c["license"] == c["agents"] == c["version-bump"] == "missing"
    assert c["delete-branch-on-merge"] == "on"


def test_no_defaults_repo_is_missing():
    c = checks(api([repo("app")], {"app": tree([])}), "app")["checks"]
    assert all(c[k] == "missing" for k in INHERITABLE)
    private = api([repo(".github", private=True), repo("app")], {"app": tree([])})
    assert checks(private, "app")["checks"]["security"] == "missing"


def test_unreadable_is_unknown_not_missing():
    get = api([repo(".github"), repo("app")],
              {".github": a.ApiError("HTTP 500", 500), "app": tree(["SECURITY.md"])})
    c = checks(get, "app")["checks"]
    assert c["security"] == "local" and c["support"] == "unknown" and c["license"] == "missing"

    get = api([repo(".github"), repo("app")],
              {".github": tree(DEFAULTS), "app": a.ApiError("HTTP 403", 403)})
    r = checks(get, "app")
    assert all(r["checks"][k] == "unknown" for k in a.FILE_CHECKS)
    assert r["notes"] == ["files: HTTP 403"]

    get = api([repo(".github"), repo("app")],
              {".github": tree(DEFAULTS), "app": tree(["README.md"], truncated=True)})
    c = checks(get, "app")["checks"]
    assert c["readme"] == "local" and c["license"] == c["security"] == "unknown"


def test_setting():
    trees = {"app": tree([])}
    off = api([repo("app", delete_branch_on_merge=False)], trees)
    assert checks(off, "app")["checks"][a.SETTING] == "off"
    hidden = api([repo("app", delete_branch_on_merge=None)], trees)
    assert checks(hidden, "app")["checks"][a.SETTING] == "unknown"


def test_exemptions():
    repos = [repo("old", archived=True), repo("forked", fork=True),
             repo("mirrored", mirror_url="https://example.com/x.git"),
             repo("site", topics=["standards-exempt-generated-docs"]),
             repo("Saved"), repo("tool", topics=["backup"])]
    get = api(repos, {"tool": tree([])})
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.json")
        with open(path, "w") as fh:
            json.dump({"exempt": {"saved": "backup"}}, fh)
        code, out, _ = cli(["--json", "--config", path], get)
        with open(path, "w") as fh:
            json.dump({"exempt": {"saved": "because"}}, fh)
        assert cli(["--config", path], get)[0] == 2
    assert code == 0
    got = {r["name"]: r["exempt"] for r in json.loads(out)}
    # An ordinary "backup" topic describes the software, so it does not exempt.
    assert got == {"old": "archived", "forked": "fork", "mirrored": "mirror",
                   "site": "generated-docs", "Saved": "backup", "tool": None}
    assert not any("/git/trees/" in c for c in get.calls if "/tool/" not in c)


def test_private_stays_out():
    repos = [repo("open"), repo("hidden", private=True)]
    get = api(repos, {"open": tree([]), "hidden": tree([])})
    _, out, err = cli([], get)
    assert "open" in out and "hidden" not in out + err
    _, out, err = cli(["--repo", "hidden"], get)
    assert "hidden" not in out + err and "1 private skipped" in err
    assert "hidden" in cli(["--include-private"], get)[1]
    get.calls.clear()
    code, out, _ = cli(["--include-private"], get, env={"GITHUB_ACTIONS": "true"})
    assert code == 2 and out == "" and get.calls == []


def test_strict_and_errors():
    full = ["README.md", "LICENSE", "AGENTS.md", ".github/workflows/version-bump.yml"]
    good = api([repo(".github"), repo("app")],
               {".github": tree(DEFAULTS + full), "app": tree(full)})
    assert cli(["--strict"], good)[0] == 0
    drift = api([repo("app")], {"app": tree(full)})
    assert cli([], drift)[0] == 0 and cli(["--strict"], drift)[0] == 1
    unknown = api([repo(".github"), repo("app", delete_branch_on_merge=None)],
                  {".github": tree(DEFAULTS + full), "app": tree(full)})
    assert cli(["--strict"], unknown)[0] == 1
    assert cli(["--repo", "nope"], drift)[0] == 2


def test_pagination():
    get = api([repo(f"r{i:03}", archived=True) for i in range(150)], {})
    assert len(json.loads(cli(["--json"], get)[1])) == 150


def test_only_get():
    done = mock.Mock(returncode=0, stdout="{}", stderr="")
    with mock.patch.object(a.subprocess, "run", return_value=done) as run:
        a.gh_get("repos/me/app")
    assert run.call_args.args[0] == ["gh", "api", "--method", "GET", "repos/me/app"]
    failed = mock.Mock(returncode=1, stdout="", stderr="gh: Not Found (HTTP 404)")
    with mock.patch.object(a.subprocess, "run", return_value=failed):
        try:
            a.gh_get("x"); raise AssertionError
        except a.ApiError as e:
            assert e.status == 404


def test_this_repo_provides_every_default():
    files = set()
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        files |= {os.path.relpath(os.path.join(base, n), ROOT).replace(os.sep, "/").lower() for n in names}
    assert [c for c in INHERITABLE if not a.has(c, files)] == []


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all passed")
