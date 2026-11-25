"""What blind scoring reads from a run, from either of two places:
  <id>         your fork, subfactories/pcc/clean-copy-<id> (built by pcc/build_fork.py, run by pcc/run_turn.py)
  study:<id>   the study's run <id>, from results/study-runs.tar.gz (the scored runs of H1-H6)
The prefix keeps the two apart, so study runs can be mixed into your own packet sets.

load(run) gives the run's committed source files (from HEAD, without tests, harness scripts and dependencies),
unredacted; its final message (the last assistant text in its session), unredacted; its arm (tc, vcc, pi, tc-noguidance,
tc-noreason, or nc for no compaction); and whether it was stopped ("turn timeout", "context limit" or None) with its cap in minutes.
blind_packets.py redacts and shuffles; nothing here is redacted."""
import json, re, subprocess, tarfile
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBS = ROOT / "subfactories/pcc"
STUDY = ROOT / "results/study-runs.tar.gz"
SRC = re.compile(r"\.(ts|js|mjs|cjs|sh|json)$")
SKIP = re.compile(r"(^|/)(node_modules|\.test|test|tests|e2e|scripts|harness)(/|$)|test|package-lock\.json|auth|\.d\.ts$")


def fork_files(proj: Path) -> dict[str, str]:
    files = subprocess.run(["git", "-C", proj, "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, text=True).stdout.split("\n")
    return {f: subprocess.run(["git", "-C", proj, "show", f"HEAD:{f}"], capture_output=True, text=True).stdout
            for f in files if f and SRC.search(f) and not SKIP.search(f)}


def final_message(session: Path) -> str:
    for line in reversed(list(open(session))):  # by "\n" only: the sessions have U+2028 inside entries
        m = (json.loads(line) if line.strip() else {}).get("message") or {}
        if m.get("role") == "assistant":
            t = "\n".join(c.get("text", "") for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "text").strip()
            if t:
                return t
    return ""


def load_fork(run: str) -> dict:
    d = SUBS / f"clean-copy-{run}"
    fork = json.load(open(d / "state/state.json"))["fork"]
    stopped = fork.get("stopped")
    return {"files": fork_files(d / "project"),
            "final_message": final_message(next((d / "state/pi/sessions").glob("*.jsonl"))),
            "arm": "nc" if fork.get("no_compaction") else fork.get("arm") or fork["compactor"],
            "stopped": None if not stopped else "context limit" if stopped == "context limit" else "turn timeout",
            "cap_minutes": fork.get("cap_minutes", 90)}


@cache
def study() -> dict[str, dict]:
    runs: dict[str, dict] = {}
    with tarfile.open(STUDY) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            _, run, kind, *rest = m.name.split("/", 3) + [""]
            data = t.extractfile(m).read().decode()
            r = runs.setdefault(run, {"files": {}})
            if kind == "meta.json":
                r.update(json.loads(data))
            elif kind == "final_message.md":
                r["final_message"] = data
            elif kind == "code":
                r["files"][m.name.split("/", 3)[3]] = data
    return runs


def load(run: str) -> dict:
    if run.startswith("study:"):
        return study()[run.removeprefix("study:")]
    return load_fork(run)
