#!/usr/bin/env bash
# Stop a no-compaction run whose context reaches LIMIT tokens (H3, as registered: 507904 = pi's compaction
# threshold for the 524288 window, 524288 - 16384), since it can't go on without compacting. The run is then scored
# on what it has committed. Checks each run id given, once a minute, while the batch (pid $2) is alive: if the last
# model call's context (input + cached + output) is at least LIMIT, the dev's pi process for that fork (found by the
# fork's path in its sandbox's command line) is stopped, and state/context-limit-stop is written in its fork.
# Log: .work/guard.log.
#   pcc/guards/context_guard.sh <limit> <batch pid> <id> [<id> ...]   (started by run_batch.sh -c <limit>)
LIMIT=$1; BATCH=$2; shift 2
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
LOG=$ROOT/.work/guard.log
while kill -0 "$BATCH" 2>/dev/null; do
  for id in "$@"; do
    f=$(ls "$ROOT"/subfactories/pcc/clean-copy-$id/state/pi/sessions/*.jsonl 2>/dev/null) || continue
    ctx=$(python3 - "$f" <<'PY'
import json, sys
for line in reversed(open(sys.argv[1]).read().splitlines()):
    m = json.loads(line).get("message") or {}
    if m.get("role") == "assistant" and m.get("usage"):
        u = m["usage"]; print(u.get("input", 0) + u.get("cacheRead", 0) + u.get("output", 0)); break
else:
    print(0)
PY
)
    [ "${ctx:-0}" -ge "$LIMIT" ] || continue
    # the marker tells pcc/run_turn.py the run was stopped here (so its blind packet says so)
    echo "$ctx" > "$ROOT/subfactories/pcc/clean-copy-$id/state/context-limit-stop"
    for b in $(pgrep -x bwrap); do
      tr '\0' ' ' < /proc/$b/cmdline 2>/dev/null | grep -q "subfactories/pcc/clean-copy-$id/" || continue
      for p in $(pgrep -P "$b"); do
        kill -TERM "$p" 2>/dev/null; sleep 10; kill -KILL "$p" 2>/dev/null
        echo "$(date '+%F %T') context_guard: $id reached context $ctx >= $LIMIT; stopped its dev (pid $p); scored on what it committed" >> "$LOG"
      done
    done
  done
  sleep 60
done
