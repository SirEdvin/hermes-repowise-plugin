"""One policy per plugin registration. Never infer a workspace from a project file."""

import hashlib
import json
import logging
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from threading import RLock
from time import monotonic as clock

from . import guidance, inventory
from .evidence import assess, digest

logger = logging.getLogger(__name__)


# Repository queries in the supported server. Not list_repos, workspace-only
# methods, mutation tools, resource adapters or an outer tool_call wrapper.
QUERIES = {
    "get_answer",
    "get_context",
    "get_symbol",
    "get_why",
    "search_codebase",
    "get_risk",
    "get_change_risk",
    "get_dependency_path",
    "get_execution_flows",
    "get_overview",
    "get_health",
    "get_dead_code",
    "get_conformance",
}


def wire_name(server, method):
    # Hermes 958a682, ASCII server keys only. tools.mcp.schema is not a
    # public plugin import. Clamp the complete sanitized name, not the key.
    name = f"mcp__{server.replace('-', '_')}__{method}"
    if len(name) <= 64:
        return name
    return name[:55] + "_" + hashlib.sha256(name.encode("ascii")).hexdigest()[:8]


def git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.fsmonitor=false", *args],
        cwd=cwd,
        env={**env, "GIT_NO_LAZY_FETCH": "1"},
        capture_output=True,
        timeout=1,
        check=True,
        text=True,
        stdin=subprocess.DEVNULL,
    ).stdout.rstrip("\n")


def selected(args):
    repo = args.get("repo") if isinstance(args, dict) else None
    return isinstance(repo, str) and bool(repo.strip())


def remember(table, key, value, limit=128):
    table.pop(key, None)
    table[key] = value
    if len(table) > limit:
        del table[next(iter(table))]


def measure(counts, evidence, start, end, repeated):
    if not evidence:
        counts["prevented"] += 1
        return
    counts["executed"] += 1
    if start is None:
        counts["unknown"] += 1
    else:
        counts["matched"] += 1
        counts["elapsed_ms"] += round(1000 * (end - start))
    if evidence.failed:
        counts["failed"] += 1
    elif evidence.fallback:
        counts["fallback"] += 1
    elif evidence.missing:
        counts["partial" if evidence.resolved else "miss"] += 1
    else:
        counts["success"] += 1
    counts.update(
        {
            key: int(n)
            for key, n in [
                ("stale", evidence.stale),
                ("resolved", evidence.resolved),
                ("missing", evidence.missing),
                ("repeated", repeated),
            ]
            if n
        }
    )


class Session:
    def __init__(self, diagnostics):
        self.totals = defaultdict(Counter) if diagnostics else None
        self.started = {}
        self.completed = {}
        self.degraded = {}
        self.queries = {}

    def observe(self, method, args, evidence):
        repo = digest(args.get("repo"))
        query = digest((method, args))
        prior = self.queries.pop(query, None)
        repeated = prior is not None and prior == evidence.fingerprint
        if evidence.fingerprint:
            remember(self.queries, query, evidence.fingerprint)
        if method == "get_answer" and (selected(args) or evidence.single):
            if evidence.fallback:
                remember(self.degraded, repo, True)
            elif evidence.synthesis:
                self.degraded.pop(repo, None)
        notes = []
        if evidence.verify:
            notes.append(evidence.verify)
        if repeated:
            notes.append("Reuse this evidence before repeating the same query.")
        if evidence.fallback or ((selected(args) or evidence.single) and repo in self.degraded):
            notes.append(
                "For this member (no-llm-provider), prefer search_codebase or get_context over get_answer."
            )
        return " ".join(notes), repeated


class Policy:
    def __init__(self, root, server, load, cwd, diagnostics, owner):
        self.diagnostics = diagnostics
        self.root, self.load, self.cwd = root, load, cwd
        self.tools = {wire_name(server, method): method for method in QUERIES}
        self.toolset = "mcp-" + server
        self.owner = owner
        self.inventory_name = wire_name(server, "list_repos")
        self.fetch = self.expected = self.single = None
        self.closed = False
        self.discovery_lock = RLock()
        self.sessions = {}
        self.lock = RLock()

    def method(self, name, *, guard=False):
        # Discovery can run after registration. Never infer ownership from a
        # lossy wire spelling (atlas-demo and atlas_demo share one name).
        method = self.tools.get(name)
        if self.closed or not method:
            return None
        try:
            owner = self.owner(name)
        except Exception:  # noqa: BLE001 - lookup failure must not let an implicit query through
            owner = None
        if owner == self.toolset or (guard and not owner):
            return method
        return None

    def session(self, key):
        now = clock()
        while self.sessions and next(iter(self.sessions.values()))[0] < now - 1800:
            del self.sessions[next(iter(self.sessions))]
        state = self.sessions[key][1] if key in self.sessions else Session(self.diagnostics)
        remember(self.sessions, key, (now, state), limit=64)
        return state

    def start(self, tool_name, session_id, tool_call_id, **_):
        if self.diagnostics and self.method(tool_name) and session_id and tool_call_id:
            with self.lock:
                state = self.session(digest(session_id))
                key = digest(tool_call_id)
                if key not in state.started and key not in state.completed:
                    remember(state.started, key, clock())

    def finish(self, tool_name, args, result, session_id, tool_call_id, status="ok", **_):
        method = self.method(tool_name)
        if not method or not session_id or not tool_call_id:
            return
        end = clock() if self.diagnostics else None
        session, key = digest(session_id), digest(tool_call_id)
        with self.lock:
            state = self.session(session)
            if key in state.completed:
                if self.diagnostics:
                    state.totals[method]["duplicates"] += 1
                return
            remember(state.completed, key, "")
            start = state.started.pop(key, None)
        blocked = status == "blocked"
        evidence = None if blocked else assess(self.member, git, args, result, status)
        with self.lock:
            # Git runs outside the lock. Don't resurrect a closed or evicted session.
            if (
                session not in self.sessions
                or self.sessions[session][1] is not state
                or key not in state.completed
            ):
                return
            note, repeated = state.observe(method, args, evidence) if evidence else ("", False)
            state.completed[key] = note
            if self.diagnostics:
                measure(state.totals[method], evidence, start, end, repeated)

    def request(self, request, api_mode, session_id=None, **_):
        notes = []
        if session_id:
            with self.lock:
                state = self.session(digest(session_id))
                for position, item in enumerate(reversed(request.get("input") or []), start=1):
                    if item.get("type") != "function_call_output":
                        break
                    note = state.completed.get(digest(item.get("call_id")))
                    if note:
                        notes.append(
                            f"RepoWise result {position} (newest first among all trailing tool outputs): {note}"
                        )
        return guidance.adapt(request, api_mode, self.cwd, notes[:16])

    def end(self, session_id, **_):
        # Hermes ends a turn here, not the conversation. Discard call data
        # before reporting; only bounded retrieval fingerprints survive.
        with self.lock:
            entry = self.sessions.get(digest(session_id))
            if not entry:
                return
            _, state = entry
            state.started.clear()
            state.completed.clear()
            totals = state.totals
            if totals:
                state.totals = defaultdict(Counter)
        if totals:
            logger.info("repowise totals: %s", json.dumps(totals, sort_keys=True))

    def finalize(self, session_id, **_):
        with self.lock:
            self.sessions.pop(digest(session_id), None)

    def close(self):
        self.closed = True

    def discover(self, tool_name):
        # Single flight, separate from the session lock. Consume the attempt
        # before calling out, so a nested notification cannot recurse.
        with self.discovery_lock:
            if self.closed or not self.fetch or self.owner(self.inventory_name) != self.toolset:
                return
            fetch, self.fetch = self.fetch, None
            reply = fetch()
            if reply is None or self.closed:
                return
            binding = inventory.decode(reply, *self.checkout(), self.load)
            if not self.closed and self.method(tool_name) and self.owner(self.inventory_name) == self.toolset:
                self.root, self.expected, self.single = binding

    def checkout(self):
        top, common = git(
            self.cwd(), "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir"
        ).splitlines()
        return Path(top).resolve(), Path(common).resolve()

    def member(self):
        if self.root is None and self.single is None:
            raise ValueError
        checkout, shared = self.checkout()
        if self.single is not None:
            if self.single != checkout and self.single / ".git" != shared:
                raise ValueError
            return checkout, {"alias": None, "path": str(self.single)}
        rows = inventory.read_map(self.root, self.load, self.expected)
        matches = []
        for row in rows:
            path = row["path"]
            if not isinstance(path, str) or not path.strip():
                raise ValueError
            primary = (self.root / path).resolve()
            if primary == checkout or primary / ".git" == shared:
                matches.append(row)
        (member,) = matches
        return checkout, member

    def route(self, tool_name="", args=None, **_):
        if not isinstance(args, dict) or selected(args) or not self.method(tool_name):
            return
        if self.root is None:
            self.discover(tool_name)
        if self.root and not self.closed:
            if self.expected and self.owner(self.inventory_name) != self.toolset:
                return
            _, member = self.member()
            if not self.closed and self.method(tool_name):
                return {"args": dict(args, repo=member["alias"])}

    def guard(self, tool_name="", args=None, **_):
        # Request middleware fails open. Independently check the final selection,
        # without touching Git, parsing YAML or starting another dispatch.
        if self.root and not selected(args) and self.method(tool_name, guard=True):
            return {"action": "block", "message": "Use list_repos and retry with an explicit alias in repo."}
