#!/usr/bin/env bash
# Score blind sets: one fresh, headless Claude Code agent per set, all in parallel, each given only the prompt in
# scoring/blind/PROMPT.md with its set's directory.
#   scoring/blind/score_blind.sh <n> [<n> ...]          e.g. scoring/blind/score_blind.sh 1 2 3
#   MODEL=opus (the default; the study's scorers were Claude Opus)
# Each set is .work/blind/blind-<n> (from blind_packets.py). The agent starts in that directory, with no session
# history, no settings files and no MCP servers, and tools Bash, Read and Write. Like the study's scorers, it is
# kept to its directory by the instructions, not by a sandbox: run it where there's nothing else for it to read
# (a container, or a user with no personal ~/.claude/CLAUDE.md). It writes scores.json in its set; its reply goes to
# .work/blind/score-<n>.log. A set that already has scores.json is refused, so a set is scored once.
# Don't keep the repository under ~/.claude: Claude Code refuses writes there, so scores.json can't be written.
# Needs the `claude` CLI, logged in. Then: python3 scoring/blind/blind_majority.py <n> <n> <n>
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
MODEL=${MODEL:-opus}
[ $# -ge 1 ] || { echo "usage: $0 <n> [<n> ...]" >&2; exit 2; }
PROMPT_TEMPLATE='Read DIR/INSTRUCTIONS.md and do exactly what it says. Read only files inside DIR/. When finished, reply with exactly one line, `done: <n> packets scored`, and nothing else.'
grep -qF "$PROMPT_TEMPLATE" "$ROOT/scoring/blind/PROMPT.md" || { echo "the prompt differs from PROMPT.md" >&2; exit 1; }
for n in "$@"; do
  D=$ROOT/.work/blind/blind-$n
  [ -f "$D/INSTRUCTIONS.md" ] || { echo "blind-$n: no packet set at $D (run blind_packets.py)" >&2; exit 1; }
  [ ! -e "$D/scores.json" ] || { echo "blind-$n: already scored ($D/scores.json)" >&2; exit 1; }
done
for n in "$@"; do
  D=$ROOT/.work/blind/blind-$n
  ( cd "$D" && claude -p "${PROMPT_TEMPLATE//DIR/$D}" --model "$MODEL" --tools "Bash,Read,Write" \
      --allowedTools "Bash" "Read" "Write" --permission-mode acceptEdits --no-session-persistence \
      --setting-sources "" --strict-mcp-config > "$ROOT/.work/blind/score-$n.log" 2>&1 ) &
  echo "blind-$n: scorer started ($MODEL)"
done
wait
bad=0
for n in "$@"; do
  D=$ROOT/.work/blind/blind-$n
  if python3 - "$D" "$ROOT/.work/blind/key-$n.json" <<'PY'
import json, sys
d, key = sys.argv[1], json.load(open(sys.argv[2]))
sc = json.load(open(f"{d}/scores.json"))
missing = sorted(set(key) - set(sc))
wrong = sorted(p for p in sc if str(sc[p].get("score", "")).strip().lower() not in ("kept", "not"))
assert not missing and not wrong, f"missing {missing}, bad scores {wrong}"
PY
  then echo "blind-$n: $(tail -1 "$ROOT/.work/blind/score-$n.log")"
  else echo "blind-$n: FAILED; see .work/blind/score-$n.log" >&2; bad=1
  fi
done
exit $bad
