"""Probe safety tests: never start a helper, even on a regression."""

import pytest
from host_probe import run


@pytest.mark.parametrize(
    "marker",
    [
        ".git", ".git/HEAD", ".repowise-workspace.yaml", ".repowise-workspace/overlay",
        ".repowise/config.yaml", ".repowise/wiki.db", ".repowise/state.json", ".repowise/.env",
    ],
)
def test_unsafe_parent(tmp_path, monkeypatch, marker):
    path = tmp_path / marker
    path.parent.mkdir(exist_ok=True)
    path.touch()
    nested = tmp_path / "subdir/tmp"
    nested.mkdir(parents=True)
    monkeypatch.setattr(run.subprocess, "run", lambda *a, **kw: pytest.fail("started a helper"))
    with pytest.raises(RuntimeError, match="unsafe probe"):
        run.launch(nested, "installed")


@pytest.mark.parametrize("marker", [".git", ".repowise-workspace.yaml", ".repowise"])
def test_unsafe_root(tmp_path, monkeypatch, marker):
    (tmp_path / marker).touch()
    monkeypatch.setattr(run.subprocess, "run", lambda *a, **kw: pytest.fail("started a helper"))
    with pytest.raises(RuntimeError, match="unsafe probe"):
        run.launch(tmp_path, "installed")


def test_user_config_is_not_an_index(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".repowise").mkdir()
    (tmp_path / ".repowise/config.yaml").touch()
    run.check_parent(tmp_path)
    (tmp_path / ".repowise/wiki.db").touch()
    with pytest.raises(RuntimeError, match="unsafe probe"):
        run.check_parent(tmp_path)


@pytest.mark.parametrize("drift", ["root", "extra", "default", "path"])
def test_wrong_inventory_is_rejected(tmp_path, drift):
    rows = [
        {"alias": name, "path": name, "absolute_path": str(tmp_path / name), "is_default": name == "alpha"}
        for name in ("alpha", "beta")
    ]
    data = {"workspace": True, "workspace_root": str(tmp_path), "default_repo": "alpha", "repos": rows}
    run.check_inventory(tmp_path, data)
    if drift == "root":
        data["workspace_root"] = str(tmp_path.parent)
    elif drift == "extra":
        rows.append(dict(rows[0], alias="extra"))
    elif drift == "default":
        data["default_repo"] = "beta"
    else:
        rows[1]["absolute_path"] = str(tmp_path.parent / "beta")
    with pytest.raises(AssertionError):
        run.check_inventory(tmp_path, data)
