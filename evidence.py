"""Classify structured evidence without retaining it or trusting prose in results."""

import hashlib
import json
import re
from dataclasses import dataclass


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).digest()


def unpack(value):
    # Hermes wraps MCP JSON as a string in result. Another transformer can
    # append a separate paragraph. Never scan arbitrary prose for objects.
    for _ in range(5):
        if isinstance(value, str):
            try:
                value, _end = json.JSONDecoder().raw_decode(value.lstrip())
            except (ValueError, RecursionError):
                return {}
        elif isinstance(value, dict):
            if "result" not in value or value.get("error"):
                return value
            value = value["result"]
        else:
            break
    return {}


@dataclass
class Evidence:
    failed: bool
    fallback: bool
    synthesis: bool
    resolved: int
    missing: int
    stale: bool
    verify: str
    fingerprint: bytes | None
    single: bool


def assess(member, git, args, result, status):
    body = unpack(result)
    meta = body.get("_meta") or {}
    targets = body.get("targets") or {}
    if not isinstance(meta, dict) or not isinstance(targets, dict):
        body, meta, targets = {}, {}, {}
    requested = [t for t in (args.get("targets") or []) if isinstance(t, str)]
    failed = status != "ok" or not body or bool(body.get("error") or body.get("isError"))
    degraded = body.get("degraded") or meta.get("degraded")
    fallback = degraded == "no-llm-provider"
    synthesis = bool(body.get("answer")) and not (degraded or failed)
    stale = bool(body.get("stale_warning") or meta.get("stale_warning"))
    resolved, missing, affected = 0, 0, set()
    for name in set(requested).union(targets):
        item = targets.get(name)
        if not isinstance(item, dict) or item.get("error") or not item:
            affected.add(name)
            missing += 1
        else:
            resolved += 1
            if item.get("stale_warning"):
                affected.add(name)
                stale = True
    paths = {t.partition("::")[0] for t in requested}
    for field in ("results", "lines", "citations"):
        entries = body.get(field)
        if not isinstance(entries, list):
            continue
        for item in entries:
            if isinstance(item, dict) and isinstance(item.get("path"), str):
                paths.add(item["path"])
    if isinstance(args.get("symbol_id"), str):
        paths.add(args["symbol_id"].partition("::")[0])
    verified = single = False
    try:
        top, row = member()
        single = row["alias"] is None and args.get("repo") is None
        if single or args.get("repo") == row["alias"]:
            head = git(top, "rev-parse", "HEAD")
            revision = (
                meta.get("indexed_commit") or body.get("indexed_commit") or row.get("last_commit_at_index")
            )
            if isinstance(revision, str) and re.fullmatch("[a-fA-F0-9]{7,64}", revision):
                verified = head.startswith(revision.lower())
                stale |= not verified
            if not paths or len(paths) > 32:
                verified = False
            else:
                for path in paths:
                    file = top / path
                    if (
                        not path
                        or path.startswith("/")
                        or not file.resolve().is_relative_to(top)
                        or file.is_symlink()
                        or not file.is_file()
                    ):
                        verified = False
                        break
                else:
                    if git(top, "status", "--porcelain", "--untracked-files=normal", "--", *sorted(paths)):
                        verified = False
                        stale = True
    except Exception:  # noqa: BLE001 - a checkout failure cannot prove freshness
        verified = False
    if stale or failed or not verified:
        affected.update(requested)
    verify = ""
    if affected or stale or failed or not verified:
        # Only refer to names from the original call. Never promote server
        # strings to instructions. Unusual names are identified by position.
        names = [
            f"`{name}`" if re.fullmatch(r"[\w./:-]{1,120}", name) else f"target #{i}"
            for i, name in enumerate(requested, 1)
            if name in affected
        ]
        verify = (
            "Verify locally in the selected checkout: "
            + (", ".join(names[:8]) or "the affected sources")
            + "."
        )
    fingerprint = None
    if not (verify or degraded):
        fingerprint = digest((str(top), head, row["path"], row["alias"], body))
    return Evidence(failed, fallback, synthesis, resolved, missing, stale, verify, fingerprint, single)
