"""Validate inventory data, never treating a server path as a search root."""

import json
from pathlib import Path

from . import _unique_settings

LIMIT = 1024 * 1024


def _body(value):
    if isinstance(value, str):
        if len(value.encode()) > LIMIT:
            raise ValueError
        value = json.loads(value, object_pairs_hook=_unique_settings)
    if not isinstance(value, dict) or value.get("error") or value.get("isError") or value.get("truncated"):
        raise ValueError
    return value


def _path(raw):
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw or ".." in Path(raw).parts:
        raise ValueError
    return Path(raw)


def _key(alias):
    if not isinstance(alias, str) or not alias or alias.strip() != alias or alias.lower() == "all":
        raise ValueError
    return alias.lower()


def mapping(rows, root, *, remote=False):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4096:
        raise ValueError
    result = {}
    for row in rows:
        alias = _key(row["alias"])
        path = root / _path(row["path"])
        if alias in result or not path.is_relative_to(root):
            raise ValueError
        if remote and (_path(row["absolute_path"]) != path or not isinstance(row["is_default"], bool)):
            raise ValueError
        result[alias] = path
    if len(set(result.values())) != len(rows):
        raise ValueError
    return result


def decode(reply, checkout, shared, load):
    if _body(reply).get("ok") is not True:
        raise ValueError
    body = _body(reply["result"])
    if "structuredContent" in reply:
        other = _body(reply["structuredContent"])
        if other.keys() == {"result"}:
            other = _body(other["result"])
        # JSON distinguishes true from 1. Python dict equality does not.
        if json.dumps(other, sort_keys=True, allow_nan=False) != json.dumps(body, sort_keys=True, allow_nan=False):
            raise ValueError
    if len(json.dumps(body, allow_nan=False)) > LIMIT:
        raise ValueError
    rows = body["repos"]
    default = _key(body["default_repo"])
    if body["workspace"] is False and body["workspace_root"] is None:
        (row,) = rows
        root = _path(row["absolute_path"])
        if (root != checkout and root / ".git" != shared) or _path(row["path"]) != root:
            raise ValueError
        single = True
    elif body["workspace"] is True:
        root = _path(body["workspace_root"])
        if root not in checkout.parents and root not in shared.parent.parents:
            raise ValueError
        single = False
    else:
        raise ValueError
    members = mapping(rows, root, remote=True)
    if [_key(row["alias"]) for row in rows if row["is_default"]] != [default]:
        raise ValueError
    if single:
        return None, None, root
    expected = members, default
    read_map(root, load, expected)
    return root, expected, None


def read_map(root, load, expected):
    path = root / ".repowise-workspace.yaml"
    if (expected and path.is_symlink()) or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError
    data = load(path.read_text(encoding="utf-8"))
    rows = data["repos"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4096:
        raise ValueError
    if expected is not None:
        members = mapping(rows, root)
        if (members, _key(data["default_repo"])) != expected:
            raise ValueError
        if any(p.resolve() != p for p in members.values()):
            raise ValueError
    else:
        # Explicit profiles can name members outside the workspace root.
        if len({_key(row["alias"]) for row in rows}) != len(rows):
            raise ValueError
    return rows
