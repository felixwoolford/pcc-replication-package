"""The dev agent: one pi turn (Qwen or a hosted model + a compactor) through the bridge, inside bubblewrap.

The code that ran every turn of the study, unchanged apart from comments.

Sandbox: the whole filesystem read-only, /work and /root hidden, and writable only:
the project, the dev's own home (state/home at /root), its /tmp (state/tmp) and its pi
state (state/pi: agent dir, session, events). Network is shared, so it can install
packages into the project (uv venv, npm), but not into the container.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from factory import config, proc, server
from factory.config import ROOT
from factory.store import Subfactory

BRIDGE = ROOT / "bridge" / "pi-bridge.mjs"
VENDOR = ROOT / "vendor" / "node_modules"
TC_PACKAGE = VENDOR / "@foliox" / "transparent-compact-pi"
# pi-vcc (dev.compactor = "vcc").
VENDOR_VCC = ROOT / "vendor-vcc" / "node_modules"
# "pi": no compaction extension, so pi's built-in compaction (a summary by the session model).
COMPACTORS: dict[str, Path | None] = {"tc": TC_PACKAGE, "vcc": VENDOR_VCC / "@sting8k" / "pi-vcc", "pi": None}
HOST_TOOLS = [Path("/root/.local/bin/uv"), Path("/root/.local/bin/uvx")]
HOST_RO_DIRS = [Path("/root/.local/share/uv/python")]


@dataclass
class DevPaths:
    sf: Subfactory

    @property
    def pi(self) -> Path:
        return self.sf.state_dir / "pi"

    @property
    def agent_dir(self) -> Path:
        return self.pi / "agent"

    @property
    def sessions(self) -> Path:
        return self.pi / "sessions"

    @property
    def events(self) -> Path:
        return self.pi / "events.jsonl"

    @property
    def home(self) -> Path:
        return self.sf.state_dir / "home"

    @property
    def tmp(self) -> Path:
        return self.sf.state_dir / "tmp"

    def session_file(self) -> Path | None:
        files = sorted(self.sessions.glob("*.jsonl"))
        return files[-1] if files else None


def compactor_package(cfg: dict[str, Any]) -> Path | None:
    name = cfg["dev"].get("compactor", "tc")
    if name not in COMPACTORS:
        raise ValueError(f"unknown dev.compactor {name!r}; one of {', '.join(COMPACTORS)}")
    return COMPACTORS[name]


def compaction_resources(cfg: dict[str, Any]) -> tuple[list[str], list[str]]:
    """The compaction extension's pi manifest: (extension paths, skill paths)."""
    pkg = compactor_package(cfg)
    if pkg is None:
        return [], []
    manifest = json.loads((pkg / "package.json").read_text())["pi"]
    ext = [str((pkg / p).resolve()) for p in manifest.get("extensions", [])]
    skills = [str((pkg / p).resolve()) for p in manifest.get("skills", [])]
    return ext, skills


def compaction_version(cfg: dict[str, Any]) -> str:
    """E.g. "tc 0.8.8", "vcc 0.11.1" or "pi 1.4.0" (pi's built-in compaction)."""
    pkg = compactor_package(cfg) or config.path(cfg, "pi_package")
    version = json.loads((pkg / "package.json").read_text())["version"]
    return f"{cfg['dev'].get('compactor', 'tc')} {version}"


def tc_version() -> str:
    return json.loads((TC_PACKAGE / "package.json").read_text())["version"]


def hosted_auth(cfg: dict[str, Any]) -> Path | None:
    """The auth file for a hosted dev model (any provider but llama.cpp), or None on llama.cpp.

    Hosted runs are opt-in, so a stray model name can't start one: the
    subfactory's factory.toml must also set [dev] hosted_model to the same provider/id. The
    login is the user's own pi auth unless [dev] auth_file names another."""
    provider, model_id = config.resolve_model(cfg, cfg["dev"]["model"])
    if provider == "llama.cpp":
        return None
    dev = cfg["dev"]
    if dev.get("hosted_model") != f"{provider}/{model_id}":
        raise ValueError(
            f"dev model {provider}/{model_id} is hosted: to use it, set [dev] hosted_model = "
            f'"{provider}/{model_id}" in the subfactory\'s factory.toml'
        )
    auth = Path(dev.get("auth_file") or Path.home() / ".pi" / "agent" / "auth.json").expanduser()
    if not auth.is_file():
        raise ValueError(f"hosted dev model: no pi auth file at {auth}")
    return auth


def models_file(cfg: dict[str, Any], provider: str, model_id: str) -> dict[str, Any]:
    """An explicit pi provider for the model (no catalog discovery), built from the user's own
    pi entry for it, with the context window overridden if asked. A hosted model keeps pi's
    own catalog entry (API, pricing, auth); only the window is overridden."""
    window = int(cfg["dev"].get("context_window") or 0)
    if provider != "llama.cpp":
        over = {"contextWindow": window} if window else {}
        return {"providers": {provider: {"modelOverrides": {model_id: over}}} if over else {}}
    user = json.loads(config.path(cfg, "user_models_file").read_text())
    override = dict(user["providers"][provider]["modelOverrides"][model_id])
    if window:
        override["contextWindow"] = window
        override["maxTokens"] = min(int(override.get("maxTokens", window)), window)
    compat = {
        "supportsStore": False,
        "supportsDeveloperRole": False,
        "supportsReasoningEffort": False,
        "supportsUsageInStreaming": True,
        "supportsStrictMode": False,
        "maxTokensField": "max_tokens",
        **override.pop("compat", {}),
    }
    entry = {
        "id": model_id,
        "name": model_id,
        "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
        **override,
        "compat": compat,
    }
    return {
        "providers": {
            provider: {
                "baseUrl": f"{cfg['paths']['llama_url']}/v1",
                "api": "openai-completions",
                "apiKey": "local",
                "models": [entry],
            }
        }
    }


def pi_settings(cfg: dict[str, Any]) -> dict[str, Any]:
    c = cfg["dev"]["compaction"]
    compaction: dict[str, Any] = {"enabled": bool(c.get("enabled", True))}
    if "reserve_tokens" in c:
        compaction["reserveTokens"] = int(c["reserve_tokens"])
    if "keep_recent_tokens" in c:
        compaction["keepRecentTokens"] = int(c["keep_recent_tokens"])
    return {"compaction": compaction}


def prepare(sf: Subfactory, cfg: dict[str, Any]) -> DevPaths:
    p = DevPaths(sf)
    hosted_auth(cfg)  # refuse an unchosen hosted model before touching anything
    for d in (p.agent_dir, p.sessions, p.home / ".local" / "bin", p.tmp):
        d.mkdir(parents=True, exist_ok=True)
    for tool in HOST_TOOLS:
        (p.home / ".local" / "bin" / tool.name).touch()  # bind-mount targets
    gitconfig = p.home / ".gitconfig"
    if not gitconfig.exists():
        gitconfig.write_text(
            "[user]\n\tname = dev\n\temail = dev@localhost\n[init]\n\tdefaultBranch = main\n"
        )
    provider, model_id = config.resolve_model(cfg, cfg["dev"]["model"])
    (p.agent_dir / "models.json").write_text(
        json.dumps(models_file(cfg, provider, model_id), indent=2) + "\n"
    )
    # pi's llama.cpp extension wants a stored credential: just the server URL, no secret.
    # A hosted model's login is bind-mounted over this file in the sandbox (bwrap_argv).
    llama = {"type": "api_key", "env": {"LLAMA_BASE_URL": cfg["paths"]["llama_url"]}}
    (p.agent_dir / "auth.json").write_text(json.dumps({"llama.cpp": llama}, indent=2) + "\n")
    if not (sf.project / ".git").exists():
        # The project is its own repo, authored as the dev (as its commits from the sandbox
        # are), whatever identity the runner's environment carries.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env |= {"HOME": str(p.home), "GIT_CONFIG_NOSYSTEM": "1"}
        git = ["git", "-C", str(sf.project)]
        for args in (
            ["init", "-q", "-b", "main"],
            ["add", "-A"],
            ["commit", "-q", "-m", "Initial commit"],
        ):
            subprocess.run([*git, *args], check=True, capture_output=True, env=env)
    return p


def bwrap_argv(sf: Subfactory, p: DevPaths, cfg: dict[str, Any]) -> list[str]:
    env = {
        "PATH": "/root/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/bin:/bin",
        "HOME": "/root",
        "USER": "root",
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "TMPDIR": "/tmp",
        "JITI_FS_CACHE": "false",
        **{k: str(v) for k, v in cfg["dev"].get("env", {}).items()},
    }
    argv = [
        "bwrap", "--unshare-user", "--unshare-pid", "--as-pid-1", "--die-with-parent",
        "--info-fd", "{info_fd}", "--clearenv",
        "--ro-bind", "/", "/", "--dev", "/dev",
        "--tmpfs", "/work", "--bind", str(p.home), "/root",
        "--bind", str(p.tmp), "/tmp",
    ]  # fmt: skip
    for tool in HOST_TOOLS:
        if tool.exists():
            argv += ["--ro-bind", str(tool), str(tool)]
    for d in HOST_RO_DIRS:
        if d.exists():
            argv += ["--ro-bind", str(d), str(d)]
    argv += [
        "--ro-bind", str(BRIDGE.parent), str(BRIDGE.parent),
        "--ro-bind", str(VENDOR), str(VENDOR),
        *(["--ro-bind", str(VENDOR_VCC), str(VENDOR_VCC)] if VENDOR_VCC.exists() else []),
        "--bind", str(p.pi), str(p.pi),
        "--bind", str(sf.project), str(sf.project),
        "--chdir", str(sf.project),
    ]  # fmt: skip
    auth = hosted_auth(cfg)
    if auth is not None:
        # Read-write, so pi can store refreshed tokens. The dev can read this file.
        argv += ["--bind", str(auth), str(p.agent_dir / "auth.json")]
    for k, v in env.items():
        argv += ["--setenv", k, v]
    return [*argv, "--", "node", str(BRIDGE)]


@dataclass
class TurnResult:
    ok: bool
    interrupted: bool
    error: str | None
    data: dict[str, Any]


def run_turn(
    sf: Subfactory, cfg: dict[str, Any], message: str | None, log: Any, command: str = "turn"
) -> TurnResult:
    """One dev turn. command "continue" (message None) resumes a session that ends mid-turn."""
    p = prepare(sf, cfg)
    provider, model_id = config.resolve_model(cfg, cfg["dev"]["model"])
    if provider == "llama.cpp":
        info = server.ensure_loaded(cfg["paths"]["llama_url"], model_id, log)
        window = int(cfg["dev"].get("context_window") or 0)
        if window and info.get("ctx_size") and window > info["ctx_size"]:
            log(f"warning: declared window {window} > server ctx {info['ctx_size']}")
    extensions, skills = compaction_resources(cfg)
    timeout_s = float(cfg["dev"]["turn_timeout_minutes"]) * 60
    session_file = p.session_file()
    request = {
        "command": command,
        "message": message,
        "sessionDir": str(p.sessions),
        "sessionFile": str(session_file) if session_file else None,
        "cwd": str(sf.project),
        "eventsFile": str(p.events),
        "timeoutMs": int(timeout_s * 1000),
        "packageDir": str(config.path(cfg, "pi_package")),
        "agentDir": str(p.agent_dir),
        "modelsFile": str(p.agent_dir / "models.json"),
        "model": {"provider": provider, "id": model_id, "thinkingLevel": cfg["dev"]["thinking"]},
        "extensions": extensions,
        "skills": skills,
        "settings": pi_settings(cfg),
    }
    res = proc.run(
        bwrap_argv(sf, p, cfg),
        input=json.dumps(request),
        timeout=timeout_s + 120,
        bwrap_info=True,
    )
    (sf.state_dir / "bridge.stderr.log").open("a").write(res.stderr)
    line = next((ln for ln in reversed(res.stdout.splitlines()) if ln.startswith("{")), "")
    try:
        data: dict[str, Any] = json.loads(line) if line else {}
    except json.JSONDecodeError:
        data = {}
    if res.interrupted or data.get("interrupted"):
        return TurnResult(False, True, "interrupted", data)
    if data.get("ok") and (data.get("reply") or not data.get("assistantErrors")):
        return TurnResult(True, False, None, data)
    if data.get("ok"):
        return TurnResult(False, False, "; ".join(data["assistantErrors"]), data)
    error = data.get("error") or f"bridge exited {res.returncode}: {res.stderr.strip()[-800:]}"
    return TurnResult(False, False, error, data)


def message_in_session(sf: Subfactory, message: str) -> bool:
    """Whether pi recorded this user message (it may not have, if killed very early)."""
    f = DevPaths(sf).session_file()
    if f is None:
        return False
    needle = json.dumps(message)[1:-1]
    return needle in f.read_text()
