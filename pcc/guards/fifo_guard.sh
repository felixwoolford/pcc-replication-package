#!/usr/bin/env bash
# Kill a dev-side process that has been blocked opening a FIFO (wchan wait_for_partner) for more than LIMIT seconds,
# e.g. a dev's test script waiting, with no timeout, on a FIFO that nothing writes to. Only processes descended from the bridge (pi-bridge.mjs) are touched. Runs while the batch (pid $2) is
# alive. Log: .work/guard.log (shared with the pty guard). As used in the study, apart from the log path and the
# batch it follows.
LIMIT=${1:-300}
BATCH=$2
LOG=$(cd "$(dirname "$0")/../.." && pwd)/.work/guard.log
under_bridge() {  # pid
  local p=$1
  while [ "$p" -gt 1 ] 2>/dev/null; do
    grep -q "pi-bridge.mjs" /proc/$p/cmdline 2>/dev/null && return 0
    p=$(awk '{print $4}' /proc/$p/stat 2>/dev/null) || return 1
  done
  return 1
}
while kill -0 "$BATCH" 2>/dev/null; do
  for d in /proc/[0-9]*; do
    p=${d#/proc/}
    [ "$(cat $d/wchan 2>/dev/null)" = "wait_for_partner" ] || continue
    age=$(ps -o etimes= -p "$p" 2>/dev/null | tr -d ' ')
    [ -n "$age" ] && [ "$age" -gt "$LIMIT" ] || continue
    under_bridge "$p" || continue
    cmd=$(tr '\0' ' ' < $d/cmdline | cut -c1-120)
    kill -TERM "$p" 2>/dev/null; sleep 2; kill -KILL "$p" 2>/dev/null
    echo "$(date '+%F %T') fifo_guard: killed $p ($cmd), blocked ${age}s on a FIFO open" >> "$LOG"
  done
  sleep 30
done
