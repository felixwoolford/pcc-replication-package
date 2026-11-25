#!/usr/bin/env bash
# Guard for one recurring hang: a dev's pty script SIGTERMs its pi child
# and waits in waitpid; pi ignores SIGTERM, so the call hangs. If a python3 under the dev's bridge
# has been in waitpid (do_wait) for over LIMIT seconds and has a live `pi` child, SIGKILL only that
# pi and print a line. Only for scripts using pty.fork and os.kill (not a script legitimately
# waiting on `pi -p`) (printed, and appended to .work/guard.log). Nothing else is touched. Runs while the batch
# (pid $2) is alive. As used in the study, apart from the log path and the batch it follows.
LIMIT=${1:-180}
BATCH=$2
LOG=$(cd "$(dirname "$0")/../.." && pwd)/.work/guard.log
while sleep 15; do
  kill -0 "$BATCH" 2>/dev/null || exit 0
  for py in $(pgrep -x python3); do
    sh=$(ps -o ppid= -p "$py" | tr -d ' ')
    grep -q "pi-bridge" /proc/$(ps -o ppid= -p "$sh" | tr -d ' ')/cmdline 2>/dev/null || continue
    # only the pattern seen: a pty-driven pi that the script itself kills, then waits for
    tr '\0' ' ' < /proc/$sh/cmdline | grep -q "pty.fork" || continue
    tr '\0' ' ' < /proc/$sh/cmdline | grep -q "os.kill(" || continue
    [ "$(cat /proc/$py/wchan 2>/dev/null)" = "do_wait" ] || continue
    for child in $(pgrep -P "$py" -x pi); do
      age=$(ps -o etimes= -p "$py" | tr -d ' ')
      [ "${age:-0}" -gt "$LIMIT" ] || continue
      # waitpid with a live pi child: has the script sent SIGTERM already (pi still alive)?
      kill -9 "$child" 2>/dev/null && \
        echo "$(date '+%F %T') PTY-GUARD: killed pi $child (child of python3 $py in waitpid, ${age}s); cwd $(readlink /proc/$sh/cwd)" | tee -a "$LOG"
    done
  done
done
