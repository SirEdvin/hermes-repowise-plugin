"""Operator-only setup. Hooks can offer this command but cannot grant access."""

import logging
import sys

from . import _home, _local, _settings

KEY = "plugins.entries.repowise.mcp_allowlist"


def offer(ctx, server):
    # Delivery can wait on a gateway loop. Never hold up the original RPC.
    from contextvars import copy_context
    from threading import Thread

    Thread(target=copy_context().run, args=(_notify, ctx, server), daemon=True).start()


def _notify(ctx, server):
    text = (f"RepoWise could not discover the workspace on {server}. "
            "Queries still use the server default unless you specify repo. "
            "To allow discovery, run `hermes repowise setup` in this profile. "
            "This requests persistent access to all tools on that server, including writes.")
    try:
        if ctx.post_message(text).ok:
            return
    except Exception:  # noqa: BLE001 - a UI is optional
        pass
    logging.getLogger(__name__).warning("%s", text)


def _server():
    options = _settings()
    if (not _local() or not options.get("adaptive", True) or "workspace" in options
            or options.get("routing") == "off"):
        raise ValueError
    return options.get("server", "repowise")


def local_server(store, server):
    # Match the configured transport by exact key. Do not iterate servers or
    # infer identity from launch arguments, the inventory or a project file.
    config = store.read("effective", on_error="raise", readonly=True, backup=False)
    target = config.get("mcp_servers", {}).get(server, {})
    return (isinstance(target.get("command"), str) and bool(target["command"].strip())
            and "url" not in target and "socket" not in target
            and target.get("transport", "stdio") == "stdio"
            and target.get("enabled", True) is True and target.get("disabled", False) is False)


def _grant(store, profile):
    home = _home()
    version = store.cas_version()
    server = _server()
    if version is None or store.home != home or store.config_path.is_symlink():
        raise ValueError
    config = store.read("raw", on_error="raise", readonly=True, backup=False)
    if not local_server(store, server):
        raise ValueError
    grants = config.get("plugins", {}).get("entries", {}).get("repowise", {}).get("mcp_allowlist", [])
    if not isinstance(grants, list) or not all(isinstance(item, str) for item in grants):
        raise ValueError
    if server in grants:
        print(f"RepoWise already has access to {server}.")
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit("Run hermes repowise setup in an interactive terminal. No grant requested.")
    print(f"Profile: {profile!r} ({str(home)!r}). MCP server: {server}.")
    print("Discovery calls list_repos. This grants the RepoWise plugin persistent full access "
          "to ALL tools on this server, including writes, subject to Hermes trust rules.")
    if input("Grant full access? [y/N] ").strip().lower() not in ("y", "yes"):
        print("No grant requested.")
        return
    if _home() != home or _server() != server or not local_server(store, server):
        raise ValueError
    store.patch_keys(set_keys={KEY: [*grants, server]}, expected_version=version)
    print(f"Granted access to {server}. Restart Hermes. To revoke, remove {server} from {KEY}.")


def register_setup(ctx):
    from hermes_cli.config import ConfigStore

    def setup(parser):
        parser.add_argument("action", choices=["setup"])

    def run(_args):
        try:
            _grant(ConfigStore.for_home(_home()), ctx.profile_name)
        except (KeyboardInterrupt, EOFError):
            raise SystemExit("Setup cancelled.") from None
        except Exception:  # noqa: BLE001 - never echo profile data or host exceptions
            raise SystemExit("Setup failed. Check the active profile, local server and routing settings.") from None

    ctx.register_cli_command("repowise", "Set up RepoWise workspace discovery", setup, run)
