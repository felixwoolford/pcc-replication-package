#!/usr/bin/env bash
# Run dev turn 1 of held forks: pcc/run_batch.sh [-j N] [-c LIMIT] <ids...>   e.g. pcc/run_batch.sh p0 p1 p2
# -c LIMIT (H3: -c 507904) stops a run whose context reaches LIMIT tokens (pcc/guards/context_guard.sh).
# Each run goes through pcc/run_turn.py. -j 1 (the default) runs them one at a time, as the study did: a llama.cpp
# server with one slot serves one dev at a time. Each run has its own sandbox home and /tmp.
# The hang guards (pcc/guards/) run while the batch does, as in the study. Log: .work/batch.log (start/end, tokens);
# per-run output in .work/batch/<id>.out.
set -u
J=1
C=
while [ "${1:-}" = "-j" ] || [ "${1:-}" = "-c" ]; do
  [ "$1" = "-j" ] && J=$2
  [ "$1" = "-c" ] && C=$2
  shift 2
done
ROOT=$(cd "$(dirname "$0")/.." && pwd)
W=$ROOT/.work
LOG=$W/batch.log
mkdir -p "$W/batch"
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
cd "$ROOT" || exit 1
"$ROOT/pcc/guards/fifo_guard.sh" 300 $$ & G1=$!
"$ROOT/pcc/guards/pty_guard.sh" 180 $$ & G2=$!
G3=
[ -n "$C" ] && { "$ROOT/pcc/guards/context_guard.sh" "$C" $$ "$@" & G3=$!; }
trap 'kill $G1 $G2 $G3 2>/dev/null' EXIT
one() {
  i=$1
  say "start $i"
  uv run python "$ROOT/pcc/run_turn.py" "pcc/clean-copy-$i" > "$W/batch/$i.out" 2>&1
  c=$(python3 - "$ROOT" "$i" <<'PY'
import json, glob, sys
root, i = sys.argv[1], sys.argv[2]
f = glob.glob(f"{root}/subfactories/pcc/clean-copy-{i}/state/pi/sessions/*.jsonl")[0]
L = [json.loads(l) for l in open(f).read().splitlines()[333:] if l.strip()]
ms = [e["message"] for e in L if e.get("type") == "message" and e["message"].get("role") == "assistant"]
u = [m.get("usage") or {} for m in ms]
st = json.load(open(f"{root}/subfactories/pcc/clean-copy-{i}/state/state.json"))
print(f"status {st['status']} · {len(ms)} calls · prompt {sum(x.get('input', 0) + x.get('cacheRead', 0) for x in u):,} "
      f"tokens · output {sum(x.get('output', 0) for x in u):,}")
PY
)
  say "end $i: $c"
}
NG=2; [ -n "$C" ] && NG=3
say "batch start (-j $J${C:+, context limit $C}): $*"
for i in "$@"; do
  while [ "$(jobs -rp | wc -l)" -ge $((J + NG)) ]; do sleep 5; done  # NG: the guards
  one "$i" &
  sleep 2
done
while [ "$(jobs -rp | wc -l)" -gt $NG ]; do sleep 5; done
say "batch done: $*"
