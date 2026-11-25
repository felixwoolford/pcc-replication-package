"""The shared llama.cpp router: model status, load and unload."""

from __future__ import annotations

import json
import time
import urllib.request
from typing import Any


def _request(url: str, body: dict[str, Any] | None = None, timeout: float = 30) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def models(base: str) -> dict[str, dict[str, Any]]:
    """id -> {"status": ..., "ctx_size": ...}"""
    out: dict[str, dict[str, Any]] = {}
    for m in _request(f"{base}/v1/models")["data"]:
        args: list[str] = m.get("status", {}).get("args", [])
        ctx = int(args[args.index("--ctx-size") + 1]) if "--ctx-size" in args else None
        # a plain llama-server (not a router) lists its one model with no status: it's loaded
        status = m.get("status", {}).get("value") if "status" in m else "loaded"
        out[m["id"]] = {"status": status, "ctx_size": ctx}
    return out


def ensure_loaded(
    base: str, model_id: str, log: Any = print, timeout: float = 900
) -> dict[str, Any]:
    """Load model_id on the router if it isn't loaded (this unloads whatever else is)."""
    info = models(base).get(model_id)
    if info is None:
        raise RuntimeError(f"{model_id} is not a model on the llama.cpp router at {base}")
    if info["status"] == "loaded":
        return info
    log(f"loading {model_id} on the llama.cpp router (was {info['status']})")
    _request(f"{base}/models/load", {"model": model_id}, timeout=timeout)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        info = models(base)[model_id]
        if info["status"] == "loaded":
            return info
        time.sleep(5)
    raise RuntimeError(f"{model_id} did not finish loading within {timeout:.0f} s")


def unload(base: str, model_id: str) -> None:
    if models(base).get(model_id, {}).get("status") in ("loaded", "loading"):
        _request(f"{base}/models/unload", {"model": model_id}, timeout=120)
