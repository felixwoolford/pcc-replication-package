"""One subfactory on disk: its files, its state.json and its transcript."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from factory.config import SUBFACTORIES

# new: being set up · ready: queued · running · waiting: question for the operator ·
# paused: stopped or errored, resumes on start · held: skipped by start · done
RUNNABLE = {"ready", "paused"}


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def initial_state() -> dict[str, Any]:
    return {
        "status": "new",
        "priority": 100,
        "created": now(),
        "updated": now(),
        "phase": "ua",  # whose step is next: "ua" or "dev"
        "dev_message": None,  # message for the next dev turn
        "dev_interrupted": False,  # the last dev turn was cut off by stop --now
        "dev_reply": None,  # last dev reply, not yet seen by the user agent
        "dev_turns": 0,
        "compactions": 0,
        "ua_turns": 0,
        "ua_sessions": {},  # backend key -> claude session id / pi session id
        "notes": [],  # from the operator, delivered with the next user-agent prompt
        "question": None,
        "answer": None,
        "error": None,
        "done_summary": None,
        "compaction_versions": {},  # dev turn -> compactor it ran with, e.g. "tc 0.8.8"
    }


@dataclass(frozen=True)
class Subfactory:
    dir: Path

    @classmethod
    def named(cls, name: str) -> Subfactory:
        d = SUBFACTORIES / name
        if not (d / "state" / "state.json").exists():
            raise SystemExit(f"no subfactory {name!r} in {SUBFACTORIES}")
        return cls(d)

    @classmethod
    def all(cls) -> list[Subfactory]:
        found = [cls(p.parent.parent) for p in SUBFACTORIES.glob("*/state/state.json")]
        return sorted(found, key=lambda s: (s.state()["priority"], s.state()["created"], s.name))

    @property
    def name(self) -> str:
        return self.dir.name

    @property
    def project(self) -> Path:
        return self.dir / "project"

    @property
    def state_dir(self) -> Path:
        return self.dir / "state"

    @property
    def transcript(self) -> Path:
        return self.state_dir / "transcript.md"

    def state(self) -> dict[str, Any]:
        return json.loads((self.state_dir / "state.json").read_text())

    def save(self, st: dict[str, Any]) -> None:
        st["updated"] = now()
        tmp = self.state_dir / "state.json.tmp"
        tmp.write_text(json.dumps(st, indent=2) + "\n")
        os.replace(tmp, self.state_dir / "state.json")

    def update(self, **changes: Any) -> dict[str, Any]:
        st = self.state()
        st.update(changes)
        self.save(st)
        return st

    def append_transcript(self, heading: str, body: str) -> None:
        with self.transcript.open("a") as f:
            f.write(f"## {heading}\n\n{body.strip()}\n\n")
