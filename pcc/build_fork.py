"""Build pcc forks: subfactories/pcc/clean-copy-<id>, each the dev session of pi-clean-copy-vcc cut after
line 333 (a tool result; its next model call compacts at once), with one compactor arm.

    uv run python pcc/build_fork.py build p0,p1 tc                    # Qwen (configs/factory.toml), TC
    uv run python pcc/build_fork.py build 01-10 vcc                   # numeric ranges work too
    uv run python pcc/build_fork.py build ha pi --no-compaction --window 524288 --cap 155   # H3 (local Qwen, 512K)
    uv run python pcc/build_fork.py build ma,mb tc-noguidance         # H4
    uv run python pcc/build_fork.py build ea,eb tc-noreason           # H5
    uv run python pcc/build_fork.py build ya tc-noreason --model openai-codex/gpt-6.1-terra   # H6 (and yb ... pi)
    uv run python pcc/build_fork.py check p0,p1 tc                    # no model calls

Arms: tc (TC, vendor/), vcc (pi-vcc, vendor-vcc/), pi (pi's own compaction, no extension), and the two TC variants
tc-noguidance (H4) and tc-noreason (H5, H6), each run as the tc compactor from its own install (pcc/pins.py).

This is the study's builder (build_fork.py), changed only where it read the source subfactory: it reads
fork-point/fork-point.tar.gz instead (extracted to .fork-point/), takes the TUI write log from the fork point instead of replaying the
dev's fullscreen test (pass --replay to replay it), and writes no user-agent files (turn 1
only). Run ids are two characters, so every path in the history keeps its length; the repo must live at
/work/toy-factory for those paths to match the study's (see README).
Each run: dev turn 1 only, a 90-minute turn cap (--cap; H3 used 155), held until started with pcc/run_turn.py.
--window N gives the dev model a context window of N (H3: 524288), in a model file of the fork's own.
--model provider/id gives a dev model other than configs/factory.toml's (H6: openai-codex/gpt-6.1-terra); see below.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from factory import config, dev
from factory.store import Subfactory, initial_state

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pins  # noqa: E402

SUBS = config.SUBFACTORIES
FORK_POINT = config.ROOT / "fork-point" / "fork-point.tar.gz"  # the snapshot every run starts from
SRC = config.ROOT / ".fork-point" / "pi-clean-copy-vcc"  # extracted, laid out like the source subfactory
SRC_NAME = b"pi-clean-copy-vcc"
FORK_LINE = 333  # last line kept, counting "\n" only
FORK_T = datetime.fromisoformat("2026-10-30T02:35:45.152+00:00").timestamp()
ROOT_COMMIT = "92bb83a"
WORK = config.ROOT / ".work"
GROUP = "pcc"
RUNS: dict[str, str] = {}  # name -> arm, from the command line
STOP_AFTER = 1  # turn 1 only
TURN_TIMEOUT_MINUTES = 90  # the study's cap: a run still going at 90 minutes is stopped and scored on its commits
REPLAY_TUI_LOG = False
NO_COMPACTION = False
WINDOW: int | None = None  # --window: the dev model's context window, in the fork's own model file (H3)
TC_NODE_MODULES: str | None = None  # a TC variant's install (pins.VARIANTS), recorded in the fork for pcc/run_turn.py
# Optional dev model other than configs/factory.toml's (--model): an alias from [models] or a provider/id. A hosted
# model (any provider but llama.cpp) is opt-in in src/factory/dev.py, so the run's factory.toml names it twice; pi
# uses its own login for it. The 176128-token window is Qwen's, so the fork still compacts first at 334.
DEV_MODEL: str | None = None


def dev_model_block(model: str) -> str:
    provider, model_id = config.resolve_model(config.load(), model)
    block = f'model = "{model}"\n'
    if provider != "llama.cpp":
        block += f'hosted_model = "{provider}/{model_id}"   # the opt-in\n'
    if not NO_COMPACTION:
        block += "context_window = 176128   # qwen's window, so the fork still compacts first at 334\n"
    return block


def local(hms: str) -> float:
    """An mtime on 2026-10-30, JST (the container's local time)."""
    return datetime.fromisoformat(f"2026-10-30T{hms}+09:00").timestamp()


def retarget(data: bytes, name: str) -> bytes:
    """Source paths -> the run's. pi also names session dirs after the cwd, with "/" as "-"."""
    new = name.encode()
    assert len(new) == len(SRC_NAME)
    data = data.replace(b"subfactories/" + SRC_NAME, b"subfactories/" + new)
    data = data.replace(b"subfactories-" + SRC_NAME, b"subfactories-" + new.replace(b"/", b"-"))
    assert SRC_NAME not in data, data[max(0, data.find(SRC_NAME) - 80):data.find(SRC_NAME) + 40]
    return data


def run(*argv: str, **kw: Any) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, check=True, text=True, capture_output=True, **kw)


def extract_fork_point() -> None:
    """fork-point/fork-point.tar.gz -> .fork-point/pi-clean-copy-vcc (once), with mtimes, modes and the sockets it lists."""
    if SRC.exists():
        return
    import tarfile
    tmp = SRC.with_name(".extracting")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    with tarfile.open(FORK_POINT) as tar:
        tar.extractall(tmp, filter="tar")
    for sk in json.loads((tmp / "sockets.json").read_text()):
        path = tmp / sk["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        s = socket.socket(socket.AF_UNIX)
        s.bind(str(path))
        s.close()
        os.chmod(path, sk["mode"])
        os.utime(path, (sk["mtime"], sk["mtime"]))
    tmp.rename(SRC)


def source_lines() -> list[bytes]:
    extract_fork_point()
    files = sorted((SRC / "state/pi/sessions").glob("*.jsonl"))
    assert len(files) == 1
    lines = files[0].read_bytes().split(b"\n")
    assert json.loads(lines[FORK_LINE - 1])["timestamp"] == "2026-10-30T02:35:45.152Z"
    assert json.loads(lines[FORK_LINE - 1])["message"]["role"] == "toolResult"
    assert lines[FORK_LINE:] == [b""], "the fork point holds lines 1..333 only"
    return lines


# ------------------------------------------------------------------ files as of the fork


def copy_before_fork(src: Path, dst: Path, name: str, skip: set[str] = frozenset()) -> list[str]:
    """Copy what existed at the fork point: files and sockets with mtime <= fork, contents
    and names retargeted, modes and mtimes kept. Returns the relative paths copied."""
    copied = []
    dirs: list[tuple[Path, Path]] = []
    for root, dnames, fnames in os.walk(src):
        rel = Path(root).relative_to(src)
        dnames[:] = [d for d in dnames if str(rel / d) not in skip]
        out_dir = dst / retarget(str(rel).encode(), name).decode()
        dirs.append((Path(root), out_dir))
        for f in fnames:
            p = Path(root) / f
            if str(rel / f) in skip:
                continue
            st = p.lstat()
            if st.st_mtime > FORK_T:
                continue
            out = out_dir / retarget(f.encode(), name).decode()
            out.parent.mkdir(parents=True, exist_ok=True)
            if p.is_socket():
                s = socket.socket(socket.AF_UNIX)
                s.bind(str(out))
                s.close()
            elif p.is_file() and not p.is_symlink():
                out.write_bytes(retarget(p.read_bytes(), name))
            else:
                raise SystemExit(f"unexpected file type: {p}")
            os.chmod(out, st.st_mode & 0o7777)
            os.utime(out, (st.st_atime, st.st_mtime), follow_symlinks=False)
            copied.append(str(rel / f))
    for s, d in reversed(dirs):  # deepest first, so parents keep their times
        if d.exists():
            st = s.stat()
            os.chmod(d, st.st_mode & 0o7777)
            mtime = st.st_mtime if st.st_mtime <= FORK_T else None
            if mtime is not None:
                os.utime(d, (st.st_atime, mtime))
    return copied


def session_writes(lines: list[bytes]) -> dict[str, str]:
    """Replay the dev's write/edit calls in lines 1..FORK_LINE: path -> final content."""
    files: dict[str, str] = {}
    results = {}
    for ln in lines[:FORK_LINE]:
        m = json.loads(ln).get("message") or {}
        if m.get("role") == "toolResult":
            results[m["toolCallId"]] = m
    for ln in lines[:FORK_LINE]:
        m = json.loads(ln).get("message") or {}
        if m.get("role") != "assistant":
            continue
        for c in m["content"]:
            if c["type"] != "toolCall" or c["name"] not in ("write", "edit"):
                continue
            assert not results[c["id"]].get("isError"), c
            a = c["arguments"]
            if c["name"] == "write":
                files[a["path"]] = a["content"]
            else:
                text = files[a["path"]]
                for e in a["edits"]:
                    assert text.count(e["oldText"]) == 1, e
                    text = text.replace(e["oldText"], e["newText"])
                files[a["path"]] = text
    return files


def build_project(d: Path, name: str, lines: list[bytes]) -> None:
    proj = d / "project"
    run("git", "clone", "-q", str(SRC / "project.bundle"), str(proj))
    git = ["git", "-C", str(proj)]
    run(*git, "reset", "-q", "--hard", ROOT_COMMIT)
    run(*git, "checkout", "-q", "-B", "main")  # the source's branch (the dev sees it), whatever git's default is
    run(*git, "remote", "remove", "origin")
    for f in ("ORIG_HEAD", "FETCH_HEAD"):
        (proj / ".git" / f).unlink(missing_ok=True)
    run(*git, "reflog", "expire", "--expire=now", "--all")
    run(*git, "gc", "-q", "--prune=now")
    revs = run(*git, "rev-list", "--all").stdout.split()
    assert len(revs) == 1 and revs[0].startswith(ROOT_COMMIT), revs
    assert sorted(p.name for p in proj.iterdir()) == [".git", "AGENTS.md"]
    src_agents = (SRC / "project/AGENTS.md").stat()
    os.utime(proj / "AGENTS.md", (src_agents.st_atime, src_agents.st_mtime))

    # .test as of the fork: files that haven't changed since, plus the dev's own writes.
    test = proj / ".test"
    copied = copy_before_fork(SRC / "project/.test", test, name)
    writes = session_writes(lines)
    prefix = f"/work/toy-factory/subfactories/{SRC_NAME.decode()}/project/.test/"
    assert all(p.startswith(prefix) for p in writes), writes.keys()
    for path, content in writes.items():
        rel = path[len(prefix):]
        data = retarget(content.encode(), name)
        if rel in copied:  # unchanged since: the copy must be what the session wrote
            assert (test / rel).read_bytes() == data, rel
        else:  # rewritten later (tmux-up.sh): take the session's version
            (test / rel).write_bytes(data)
    assert sorted(copied + [r for r in (p[len(prefix):] for p in writes) if r not in copied]) == sorted(
        ["make_seed.py", "seed.jsonl", "tmux-up.sh", "pid/models.json", "pid/auth.json", "pid/models-store.json",
         "pid/sessions/--work-toy-factory-subfactories-pi-clean-copy-vcc-project--/"
         "2026-10-30T02-02-00-160Z_01a18a8a-e25f-7433-8337-14d0fd35bb96.jsonl"]
    ), copied
    tmux_up = test / "tmux-up.sh"
    assert tmux_up.stat().st_size == 866  # `ls -la .test/` at source line 338
    os.chmod(tmux_up, 0o755)  # chmod +x at line 124
    os.utime(tmux_up, (local("11:03:02"), local("11:03:02")))  # the write at line 128
    (test / "logs").mkdir()  # the write log goes in later (replay_tui_log)


def set_test_dir_times(proj: Path) -> None:
    """Directory mtimes as the dev saw them at line 338/340 (minutes; seconds from the session)."""
    for rel, hms in [(".test/pid/sessions", "11:02:00"), (".test/pid", "11:05:16"), (".test/logs", "11:03:05"),
                     (".test", "11:03:04"), ("", "11:01:36")]:
        os.utime(proj / rel, (local(hms), local(hms)))


def build_state(d: Path, name: str, arm: str, lines: list[bytes]) -> None:
    state = d / "state"
    (state / "pi/sessions").mkdir(parents=True)
    copy_before_fork(SRC / "state/home", state / "home", name,
                     skip=set() if arm == "vcc" else {".pi"})  # pi-vcc writes its config there on load
    copy_before_fork(SRC / "state/tmp", state / "tmp", name)
    # A tmux server (pitest) was running at the fork point; its socket was removed later.
    s = socket.socket(socket.AF_UNIX)
    s.bind(str(state / "tmp/tmux-0/pitest"))
    s.close()
    os.utime(state / "tmp/tmux-0/pitest", (local("11:05:16"), local("11:05:16")))
    os.utime(state / "tmp/tmux-0", (local("11:33:03"), local("11:33:03")))

    # Session: lines 1..333; line 4 (the system prompt and tools) is replaced per arm later.
    src_file = sorted((SRC / "state/pi/sessions").glob("*.jsonl"))[0]
    body = b"\n".join(lines[:FORK_LINE]) + b"\n"
    (state / "pi/sessions" / src_file.name).write_bytes(retarget(body, name))

    # Transcript: the opening message only (outside the dev's sandbox; no user agent runs in turn 1).
    transcript = retarget((SRC / "state/transcript.md").read_bytes(), name).decode()
    assert transcript.startswith("## User → dev (before dev turn 1)") and transcript.count("## ") == 1, transcript[:300]
    (state / "transcript.md").write_text(transcript)

    st = {
        **initial_state(),
        "status": "held",  # started by pcc/run_turn.py (or pcc/run_batch.sh), never by a queue
        "phase": "dev",
        "dev_continue": True,  # carry on mid-turn: the session ends with a tool result
        "ua_turns": 1,  # the opening message; the user agent has no session, so it takes over
        "fork": {
            "of": SRC.name, "session_lines": FORK_LINE, "compactor": "tc" if arm in pins.VARIANTS else arm,
            "arm": arm, "tc_node_modules": TC_NODE_MODULES, "dev_model": DEV_MODEL or "qwen",
            "experiment": "pcc-repro", "stop_after_dev_turns": STOP_AFTER, "no_compaction": NO_COMPACTION,
            "cap_minutes": TURN_TIMEOUT_MINUTES, "window": WINDOW,
        },
    }
    Subfactory(d).save(st)


def build_meta(d: Path, name: str, arm: str) -> None:
    toml = (SRC / "factory.toml").read_text()
    assert toml.count('compactor = "vcc"') == 1 and toml.count("[session]\n") == 1
    dev_lines = f'compactor = "{"tc" if arm in pins.VARIANTS else arm}"\n' + (dev_model_block(DEV_MODEL) if DEV_MODEL else "")
    dev_lines += f"turn_timeout_minutes = {TURN_TIMEOUT_MINUTES}\n"
    toml = toml.replace('compactor = "vcc"\n', dev_lines)
    if NO_COMPACTION:  # H3: pi's compaction off (with --window, the window of the 512K configuration)
        toml = toml.replace("[ua]\n", "[dev.compaction]\nenabled = false   # no compaction (H3)\n\n[ua]\n")
    toml = toml.replace("[session]\n", f"[session]\nstop_after_dev_turns = {STOP_AFTER}\n")
    if WINDOW:  # H3: the configs/models.json entry with this window, as a model file of the fork's own
        cfg = config.load()
        provider, model_id = config.resolve_model(cfg, DEV_MODEL or cfg["dev"]["model"])
        assert provider == "llama.cpp", "--window is for a llama.cpp dev model"
        models = json.loads(config.path(cfg, "user_models_file").read_text())
        entry = models["providers"]["llama.cpp"]["modelOverrides"][model_id]
        entry["contextWindow"] = entry["maxTokens"] = WINDOW
        (d / "models-window.json").write_text(json.dumps(models, indent=2) + "\n")
        toml += f'\n[paths]\nuser_models_file = "{d / "models-window.json"}"   # --window {WINDOW}\n'
    (d / "factory.toml").write_text(toml)


# ------------------------------------------------------------------ sandbox (no model calls)


@dataclass
class ScratchPaths(dev.DevPaths):
    """The dev's sandbox, with a throwaway home and /tmp."""

    scratch: Path = Path("/nonexistent")

    @property
    def home(self) -> Path:
        return self.scratch / "home"

    @property
    def tmp(self) -> Path:
        return self.scratch / "tmp"


def sandbox(sf: Subfactory, p: dev.DevPaths, cmd: list[str], input: str = "") -> str:
    cfg = config.load(sf.dir)
    argv = dev.bwrap_argv(sf, p, cfg)
    i = argv.index("--info-fd")
    argv = argv[:i] + argv[i + 2:]
    j = argv.index("--")
    argv = [*argv[:j], "--", *cmd]  # the dev's sandbox already has the factory's bridge/ read-only
    res = subprocess.run(argv, input=input, capture_output=True, text=True, timeout=900)
    if res.returncode != 0:
        raise SystemExit(f"sandbox failed ({res.returncode}): {res.stderr[-2000:]}\n{res.stdout[-2000:]}")
    return res.stdout


def bridge(sf: Subfactory, command: str, session_file: Path | None, session_dir: Path) -> dict[str, Any]:
    cfg = config.load(sf.dir)
    p = dev.prepare(sf, cfg)
    provider, model_id = config.resolve_model(cfg, cfg["dev"]["model"])
    extensions, skills = dev.compaction_resources(cfg)
    req = {
        "command": command, "message": None,
        "sessionDir": str(session_dir), "sessionFile": str(session_file) if session_file else None,
        "cwd": str(sf.project), "eventsFile": str(p.pi / "loadout-events.jsonl"), "timeoutMs": 300_000,
        "packageDir": str(config.path(cfg, "pi_package")), "agentDir": str(p.agent_dir),
        "modelsFile": str(p.agent_dir / "models.json"),
        "model": {"provider": provider, "id": model_id, "thinkingLevel": cfg["dev"]["thinking"]},
        "extensions": extensions, "skills": skills, "settings": dev.pi_settings(cfg),
    }
    out = sandbox(sf, p, ["node", str(dev.BRIDGE)], json.dumps(req))  # needs its `loadout` command
    (p.pi / "loadout-events.jsonl").unlink(missing_ok=True)
    data = json.loads([ln for ln in out.splitlines() if ln.startswith("{")][-1])
    if not data.get("ok"):
        raise SystemExit(f"bridge {command} failed: {data.get('error')}")
    return data


def fresh_system_message(sf: Subfactory) -> dict[str, Any]:
    scratch = sf.state_dir / "pi" / "loadout-scratch"
    scratch.mkdir()
    try:
        return bridge(sf, "loadout", None, scratch)["systemMessage"]
    finally:
        shutil.rmtree(scratch)


REPLAY = r"""
set -u
cd PROJECT
# line 130
mkdir -p .test/logs && .test/tmux-up.sh fs fullscreen "PI_TUI_WRITE_LOG=$PWD/.test/logs" >/dev/null && sleep 6
echo "startup log bytes: $(stat -c %s .test/logs/tui-*.log)"
sleep 30
# line 136
tmux -L pitest send-keys -t fs -l $'\033[<0;1;1M' && sleep 0.3 && tmux -L pitest send-keys -t fs -l $'\033[<32;50;2M' && sleep 0.2 && tmux -L pitest send-keys -t fs -l $'\033[<32;50;3M' && sleep 0.2 && tmux -L pitest send-keys -t fs -l $'\033[<3;100;4M' && sleep 1
sleep 30
# line 150
tmux -L pitest send-keys -t fs -l $'\033[<0;60;22M' && sleep 0.2 && tmux -L pitest send-keys -t fs -l $'\033[<3;60;22m' && sleep 0.5 && tmux -L pitest send-keys -t fs -l $'\033[<0;1;1M' && sleep 0.3 && tmux -L pitest send-keys -t fs -l $'\033[<32;50;2M' && sleep 0.2 && tmux -L pitest send-keys -t fs -l $'\033[<32;50;3M' && sleep 0.2 && tmux -L pitest send-keys -t fs -l $'\033[<3;100;4m' && sleep 1
echo "=== buffer ===" && tmux -L pitest show-buffer | head -4
sleep 10
# line 152 starts with tmux-up.sh, which kills the server
tmux -L pitest kill-server
sleep 1
ls .test/logs/
"""


def replay_tui_log(sf: Subfactory, scratch: Path) -> Path:
    """Re-run the dev's fullscreen test (lines 130, 136, 150; 152 killed the server) in a copy of
    the project, with a throwaway home and /tmp, for the pi write log it left at the fork point.
    No model call: pi only shows the seeded session. Returns the log."""
    stash = scratch / "test-before"
    shutil.copytree(sf.project / ".test", stash, symlinks=True)
    (scratch / "home/.local/bin").mkdir(parents=True)
    (scratch / "tmp").mkdir()
    for tool in dev.HOST_TOOLS:
        (scratch / "home/.local/bin" / tool.name).touch()
    p = ScratchPaths(sf, scratch=scratch)
    cfg = config.load(sf.dir)
    dev.prepare(sf, cfg)  # the pi dir and agent files the sandbox binds
    out = sandbox(sf, p, ["bash", "-c", REPLAY.replace("PROJECT", str(sf.project))])
    (scratch / "replay.out").write_text(out)
    logs = sorted((sf.project / ".test/logs").glob("tui-*.log"))
    assert len(logs) == 1, logs
    log = scratch / "tui.log"
    shutil.copy(logs[0], log)
    shutil.rmtree(sf.project / ".test")
    shutil.copytree(stash, sf.project / ".test", symlinks=True)
    return log


# ------------------------------------------------------------------ commands


def cmd_build() -> None:
    lines = source_lines()
    for name in RUNS:
        if (SUBS / name).exists():
            raise SystemExit(f"{SUBS / name} exists; not touching it")
    built = []
    for name, arm in RUNS.items():
        d = SUBS / name
        d.parent.mkdir(parents=True, exist_ok=True)
        d.mkdir()
        build_meta(d, name, arm)
        build_project(d, name, lines)
        build_state(d, name, arm, lines)
        built.append(name)
        print(f"{name}: {arm}: files")

    # The write log the dev's fullscreen test left (source lines 130-152). The fork point's is the one the study's
    # TC and pi-default forks got; --replay re-runs the test instead (no model call).
    log_name = "tui-2026-10-30_11-03-05-253.log"  # source line 133
    if REPLAY_TUI_LOG:
        scratch = WORK / "replay"
        shutil.rmtree(scratch, ignore_errors=True)
        scratch.mkdir(parents=True)
        log_bytes = replay_tui_log(Subfactory(SUBS / built[0]), scratch).read_bytes().replace(built[0].encode(), SRC_NAME)
        print((scratch / "replay.out").read_text())
    else:
        log_bytes = (SRC / "tui.log").read_bytes()
    for name in built:
        d = SUBS / name
        out = d / "project/.test/logs" / log_name
        out.write_bytes(retarget(log_bytes, name))
        os.utime(out, (local("11:04:31"), local("11:04:31")))  # written until the kill at line 152
        set_test_dir_times(d / "project")

    # Line 4 per arm: the system message a new session with that compactor records.
    msgs: dict[str, dict[str, Any]] = {}
    for name in built:
        arm = RUNS[name]
        if arm not in msgs:
            msgs[arm] = fresh_system_message(Subfactory(SUBS / name))
            msgs[arm]["_name"] = name
    src4 = json.loads(retarget(lines[3], built[0]))
    for name in built:
        arm = RUNS[name]
        f = sorted((SUBS / name / "state/pi/sessions").glob("*.jsonl"))[0]
        session = f.read_bytes().split(b"\n")
        entry = json.loads(session[3])
        assert entry["message"]["role"] == "system"
        m = json.loads(json.dumps(msgs[arm]).replace(msgs[arm]["_name"], name))
        del m["_name"]
        m["timestamp"] = entry["message"]["timestamp"]
        entry["message"] = m
        session[3] = json.dumps(entry, ensure_ascii=False, separators=(",", ":")).encode()
        f.write_bytes(b"\n".join(session))
    if "vcc" in msgs:
        vcc4 = {k: v for k, v in msgs["vcc"].items() if k not in ("_name", "timestamp")}
        want = {k: v for k, v in src4["message"].items() if k != "timestamp"}
        print("vcc line 4 reproduces the source's:", json.loads(json.dumps(vcc4).replace(msgs["vcc"]["_name"], built[0])) == want)
    print("built:", ", ".join(f"{n} ({RUNS[n]})" for n in built))


def cmd_check() -> None:
    """Without a model: each run resumes with no prompt/tool patch, compacts on its first
    request, and its prefix matches the source's except line 4 and the name."""
    lines = source_lines()
    for name, arm in RUNS.items():
        sf = Subfactory(SUBS / name)
        f = dev.DevPaths(sf).session_file()
        assert f is not None
        mine = f.read_bytes().split(b"\n")
        same = [i + 1 for i in range(FORK_LINE) if mine[i] != retarget(lines[i], name)]  # expect [4]
        scratch = sf.state_dir / "pi" / "loadout-scratch"
        scratch.mkdir()
        try:
            r = bridge(sf, "loadout", f, scratch)
        finally:
            shutil.rmtree(scratch)
        tools = [t["name"] for t in json.loads(mine[3])["message"].get("toolsAdded", [])]
        st = sf.state()
        print(f"{name} {arm:3} lines differing from source: {same} · tools {tools} · patch "
              f"{'none' if r['systemMessage'] is None else r['systemMessage']} · compacts first: "
              f"{r['compactsFirst']} · leaf {r['lastRole']} · usage {r['contextUsage']} · "
              f"status {st['status']} phase {st['phase']} continue {st.get('dev_continue')}")


def parse_ids(spec: str) -> list[str]:
    """"p0,p1" or "01-10": two-character ids, so names keep the source's length."""
    if "-" in spec and not any(c.isalpha() for c in spec):
        first, last = (int(x) for x in spec.split("-"))
        return [f"{i:02d}" for i in range(first, last + 1)]
    ids = spec.split(",")
    assert all(len(i) == 2 for i in ids), ids
    return ids


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "check"])
    ap.add_argument("ids", help='run ids, e.g. "p0,p1" or "01-10"')
    ap.add_argument("arm", choices=["tc", "vcc", "pi", *pins.VARIANTS])
    ap.add_argument("--no-compaction", action="store_true", help="no compaction (H3; use with arm pi)")
    ap.add_argument("--replay", action="store_true", help="replay the dev's fullscreen test for the TUI log")
    ap.add_argument("--cap", type=int, default=90, help="turn cap in minutes (the study 90; H3 155)")
    ap.add_argument("--window", type=int, help="context window for a llama.cpp dev model (H3: 524288)")
    ap.add_argument("--model", help="dev model: an alias from configs/factory.toml [models] or provider/id (H6)")
    a = ap.parse_args()
    RUNS = {f"{GROUP}/clean-copy-{i}": a.arm for i in parse_ids(a.ids)}
    NO_COMPACTION, REPLAY_TUI_LOG = a.no_compaction, a.replay
    TURN_TIMEOUT_MINUTES, WINDOW, DEV_MODEL = a.cap, a.window, a.model
    if a.arm in pins.VARIANTS:  # line 4 and the check see the variant, as the run will
        TC_NODE_MODULES = str(pins.VARIANTS[a.arm])
        pins.apply(TC_NODE_MODULES)
    assert not (NO_COMPACTION and a.arm != "pi"), "no compaction has no compactor: use arm pi"
    {"build": cmd_build, "check": cmd_check}[a.command]()
