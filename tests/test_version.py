import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from version import bump, compute, apply

def t(tags, kind="patch", exact=""):
    return compute(tags, kind, exact)["tag"]

def test_rule():
    assert bump((3, 2, 9), "patch") == (3, 3, 0)
    assert bump((3, 9, 9), "patch") == (4, 0, 0)
    assert bump((3, 2, 4), "patch") == (3, 2, 5)
    assert bump((3, 9, 4), "minor") == (4, 0, 0)
    assert bump((3, 2, 4), "minor") == (3, 3, 0)
    assert bump((3, 2, 4), "major") == (4, 0, 0)
    assert bump((1, 2, 14), "patch") == (1, 3, 0)
    assert bump((0, 10, 0), "patch") == (1, 0, 0)

def test_tags():
    assert t([]) == "v0.1.0"
    assert t(["corpus-v2", "handoff-packages"]) == "v0.1.0"
    assert t(["v1.0.1", "v0.9.9", "v0.9.7"]) == "v1.0.2"
    assert t(["v0.9.9"]) == "v1.0.0"
    assert t(["2.3.8", "2.3.7"]) == "2.3.9"
    assert t(["2.3.9"]) == "2.4.0"
    assert t(["v1.3.1", "v1.3", "v1.2.0"]) == "v1.3.2"
    assert t(["0.1"]) == "0.1.1"
    assert t(["v1.0.1"], "minor") == "v1.1.0"
    assert t(["v1.0.1"], exact="2.0.0") == "v2.0.0"
    try:
        t(["v1.0.1"], exact="1.0.0"); raise AssertionError
    except SystemExit:
        pass

def test_stable_boundaries():
    for old, new in {"1.7.1": "1.7.2", "1.7.9": "1.8.0", "1.9.9": "2.0.0",
                     "1.7.19": "1.8.0", "1.7.20": "1.8.0"}.items():
        assert t([old]) == new

def test_beta_tags_are_separate():
    # A multi-digit beta counter neither carries nor changes the next stable version.
    assert t(["v1.7.9", "v1.8.0-beta.9", "v1.8.0-beta.10"]) == "v1.8.0"
    assert t(["v1.7.1", "v1.9.0-beta.12"]) == "v1.7.2"

def test_apply():
    d = tempfile.mkdtemp()
    os.makedirs(f"{d}/custom_components/x"); os.makedirs(f"{d}/addon")
    open(f"{d}/custom_components/x/manifest.json", "w").write('{\n  "domain": "x",\n  "version": "1.0.1"\n}\n')
    open(f"{d}/package.json", "w").write('{\n  "name": "p",\n  "version": "0.0.0",\n  "dependencies": {"a": {"version": "9"}}\n}\n')
    open(f"{d}/pyproject.toml", "w").write('[build-system]\nrequires=[]\n[project]\nname = "x"\nversion = "1.0.1"\n[tool.other]\nversion = "keep"\n')
    open(f"{d}/addon/config.yaml", "w").write('name: A\nversion: "1.0.1"\nslug: a\n')
    open(f"{d}/config.yaml", "w").write('version: 5\nfoo: bar\n')  # not an add-on: untouched
    changed = apply("1.0.2", d)
    assert sorted(changed) == sorted(["custom_components/x/manifest.json", "package.json", "pyproject.toml", "addon/config.yaml"])
    assert json.load(open(f"{d}/package.json"))["dependencies"]["a"]["version"] == "9"
    assert json.load(open(f"{d}/package.json"))["version"] == "1.0.2"
    assert 'version = "keep"' in open(f"{d}/pyproject.toml").read()
    assert 'version = "1.0.2"' in open(f"{d}/pyproject.toml").read()
    assert open(f"{d}/addon/config.yaml").read() == 'name: A\nversion: "1.0.2"\nslug: a\n'
    assert open(f"{d}/config.yaml").read() == 'version: 5\nfoo: bar\n'
    assert apply("1.0.2", d) == []  # idempotent

if __name__ == "__main__":
    test_rule(); test_tags(); test_stable_boundaries(); test_beta_tags_are_separate(); test_apply(); print("all passed")
