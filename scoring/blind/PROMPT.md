# The blind scorer's prompt

Each blind scorer was a fresh agent (a Claude Code general-purpose subagent on Claude Opus), one per packet set and three sets per
hypothesis, given no other context, and this prompt with `DIR` replaced by its packet directory:

```
Read DIR/INSTRUCTIONS.md and do exactly what it says. Read only files inside DIR/. When finished, reply with exactly one line, `done: <n> packets scored`, and nothing else.
```

`DIR` is what `scoring/blind/blind_packets.py` prints (`.work/blind/blind-<n>`, as an absolute path). Scores land in
`DIR/scores.json`; the packet-to-run key is kept outside the packet directory, in `.work/blind/key-<n>.json`.
