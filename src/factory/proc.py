"""Run one child process at a time so that the runner can interrupt it.

`interrupt()` (called from the runner's SIGTERM handler) sends SIGTERM to the child's
graceful target, the process that handles it (for bwrap, the sandboxed pid 1), and
SIGKILLs the whole process group if it has not exited after a grace period.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

GRACE_SECONDS = 20

_child: subprocess.Popen[str] | None = None
_target: int | None = None
_interrupted_at: float | None = None


@dataclass
class Result:
    returncode: int
    stdout: str
    stderr: str
    interrupted: bool
    timed_out: bool


def interrupt() -> None:
    global _interrupted_at
    if _interrupted_at is None:
        _interrupted_at = time.monotonic()
    _signal(signal.SIGTERM)


def interrupted() -> bool:
    return _interrupted_at is not None


def _signal(sig: int) -> None:
    if _child is None or _child.poll() is not None:
        return
    try:
        if sig == signal.SIGKILL or _target is None:
            os.killpg(_child.pid, sig)
        else:
            os.kill(_target, sig)
    except ProcessLookupError:
        pass


def run(
    argv: list[str],
    *,
    input: str = "",
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float,
    bwrap_info: bool = False,
) -> Result:
    """Run argv to completion. With bwrap_info, argv must contain the placeholder
    "{info_fd}" right after "--info-fd"; SIGTERM then goes to the sandboxed process."""
    global _child, _target
    pass_fds: tuple[int, ...] = ()
    r = w = -1
    if bwrap_info:
        r, w = os.pipe()
        argv = [str(w) if a == "{info_fd}" else a for a in argv]
        pass_fds = (w,)
    _child = subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        env=env,
        text=True,
        start_new_session=True,
        pass_fds=pass_fds,
    )
    _target = _child.pid
    if bwrap_info:
        os.close(w)
        with os.fdopen(r) as f:
            raw = f.read()  # EOF when bwrap closes the fd (or fails to start)
        if raw.strip():
            _target = int(json.loads(raw)["child-pid"])
    if interrupted():
        _signal(signal.SIGTERM)
    deadline = time.monotonic() + timeout
    timed_out = False
    kill_after: float | None = None
    pending: str | None = input
    try:
        while True:
            try:
                # A retried communicate() keeps writing the same input and keeps the output.
                out, err = _child.communicate(input=pending, timeout=2)
                break
            except subprocess.TimeoutExpired:
                pending = None
                t = time.monotonic()
                if not timed_out and t > deadline:
                    timed_out = True
                    _signal(signal.SIGTERM)
                    kill_after = t + GRACE_SECONDS
                if kill_after is None and _interrupted_at is not None:
                    kill_after = _interrupted_at + GRACE_SECONDS
                if kill_after is not None and t > kill_after:
                    _signal(signal.SIGKILL)
        return Result(_child.returncode, out, err, interrupted(), timed_out)
    finally:
        _child = None
        _target = None
