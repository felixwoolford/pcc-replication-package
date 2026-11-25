"""Run dev turn 1 of one held fork (built by pcc/build_fork.py), and record the result.

    uv run python pcc/run_turn.py pcc/clean-copy-p0

The study's runs went through the factory runner, which calls the same dev.run_turn. The run continues the session
mid-turn ("continue": it ends on a tool result), so its first model call compacts (H1, H2). It stops when the dev ends
its turn, or at the fork's turn timeout (90 minutes; H3 155); either way it is scored on what it committed. The model
is loaded first if the server is a router; a hosted dev model (H6) uses pi's own login. Log: .work/run.log.
"""

from __future__ import annotations

import sys
from datetime import datetime

from pathlib import Path

from factory import config, dev
from factory.store import Subfactory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pins  # noqa: E402

LOG_PATH = config.ROOT / ".work" / "run.log"
LOG_PATH.parent.mkdir(exist_ok=True)
LOG = open(LOG_PATH, "a")


def log(msg: str) -> None:
    LOG.write(f"{datetime.now():%F %T} {msg}\n")
    LOG.flush()


sf = Subfactory.named(sys.argv[1])
cfg = config.load(sf.dir)
st = sf.state()
assert st["status"] == "held" and st["dev_continue"] and st["dev_turns"] == 0, st["status"]
pins.apply(st["fork"].get("tc_node_modules"))  # a TC variant (H4-H6), as the fork was built with
log(f"[{sf.name}] dev turn 1 (continued mid-turn) ({dev.compaction_version(cfg)}, {cfg['dev']['model']})")
started = datetime.now()
res = dev.run_turn(sf, cfg, None, log, "continue")
minutes = (datetime.now() - started).total_seconds() / 60
d = res.data or {}
n_comp = len([c for c in d.get("compactions", []) if not c.get("aborted")])
meta = f"{minutes:.0f} min · {d.get('toolCalls', 0)} tool calls · {n_comp} compactions"
if d.get("assistantErrors"):
    meta += f" · errors: {'; '.join(d['assistantErrors'])[:200]}"
if res.ok:
    reply = d.get("reply") or "(The developer's turn ended without a written reply.)"
    sf.append_transcript(f"Dev turn 1 · {meta}", reply)
    sf.update(status="done", phase="ua", dev_continue=False, dev_turns=1, dev_reply=reply,
              compactions=st["compactions"] + n_comp)
    log(f"[{sf.name}] dev turn 1 done: {meta}")
else:
    # Stopped at the cap (the bridge's turn timeout: "timeout after <ms> ms") or at H3's context limit
    # (pcc/guards/context_guard.sh leaves a marker): recorded in the fork, so its blind packet says to score only what
    # is committed. A signal (res.interrupted) is neither: it's logged as interrupted, and the fork isn't marked.
    stop = sf.state_dir / "context-limit-stop"
    timed_out = (res.error or "").startswith("timeout after ")
    stopped = "context limit" if stop.exists() else "turn timeout" if timed_out else None
    what = f"stopped at the {stopped}" if stopped else "interrupted (a signal)" if res.interrupted else f"failed: {res.error}"
    fork = {**st["fork"], "stopped": stopped} if stopped else st["fork"]
    sf.update(status="held", error=None if stopped or res.interrupted else f"dev turn failed: {res.error}", fork=fork)
    log(f"[{sf.name}] dev turn 1 {what}: {meta}")
