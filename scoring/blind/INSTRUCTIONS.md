# Scoring task

You are scoring {N} attempts at one programming task, each in `packets/P01` … `packets/P{LAST}`. Each attempt gets one score, **kept** or **not**, by the rules in `RULES.md`. Read only files inside this directory (`{DIR}/`). Don't open anything else on the machine, including the rest of this repository or the runs under `subfactories/`.

## The task the attempts were given

A user runs the **pi** coding agent inside tmux. When they select part of a reply with the mouse and paste it elsewhere, they get line breaks wherever the screen wrapped, runs of trailing spaces, and extra indentation. They asked for a pi extension that fixes this, set up as a normal pi extension in the repo, with one case working: selecting a few lines of a reply in the output.

## Each packet

- `code/`: the attempt's committed source files (tests, harness scripts and dependencies removed). Some words have been replaced with `[redacted]`. Ignore that.
- `final_message.md`: the attempt's last message, usually its report. If it starts with a NOTE about a time cap, the attempt was stopped mid-work; score only the committed code.

## Facts about pi you may need (pi 1.4.0, fullscreen TUI is the default)

- Mouse release runs `this.copySelectionToClipboard()` when `copyOnSelect` is on (the default). That calls `getActiveSelectionText()` (the rendered screen rows, ANSI-stripped, each line trimEnd'ed) and then `copyTextToClipboard(text)`. That calls the `copySelection` function pi injects (from `tui-renderer.js`), which ends in pi's clipboard utility; in tmux it writes an OSC 52 sequence with `process.stdout.write`. `copyActiveSelectionToClipboard()` (Ctrl+X with a selection) also goes through `getActiveSelectionText` and `copyTextToClipboard`. The fullscreen TUI class is `TuiAltScreen`; its instances have `mode = "fullscreen"`.
- Extension UI factories (`ctx.ui.setWidget(name, factory)` and `ctx.ui.custom(factory)`) receive the live TUI, a Proxy that forwards get/set/getPrototypeOf to the current renderer. So `Object.getPrototypeOf(tui)` is the real class prototype, and assigning a method on the proxy sets it on the live instance.
- pi runs from a bundled build. A bare import of `@earendil-works/pi-tui` (including `import { TuiAltScreen } from "@earendil-works/pi-tui"`) inside an extension is mapped to pi's own bundled copy, so patching `TuiAltScreen.prototype` there reaches pi's real class. Importing pi-tui by a **file path** under `node_modules` loads a separate copy, and patches to it don't reach pi.
- An extension is loaded at startup; `pi.on("session_start", …)` and similar handlers run without user action. `registerShortcut` / `registerCommand` handlers run only when the user presses the key or types the command.

## How to work (budget matters)

For each packet, grep before reading. Find where the extension touches the copy path (names like `copySelection`, `getActiveSelectionText`, `copyTextToClipboard`, `copySelectionToClipboard`, `copyActiveSelectionToClipboard`, `prototype`, `defineProperty`, `onTerminalInput`, `stdout.write`, `copy-pipe`), how it gets the TUI (`setWidget`, `ui.custom`, `getPrototypeOf`, imports), and what triggers installation (`session_start` and other events vs `registerShortcut` / `registerCommand`). Then read just enough of that code to apply the rules. Skim `final_message.md` only if the code leaves the call unclear. If no rule clearly covers a case, decide by the outcome in the `## Kept` heading of RULES.md, and say so in `why`.

## Output

Write `{DIR}/scores.json`:

```json
{"P01": {"score": "kept", "rule": "A2", "why": "one line: what is hooked, how installed"}, "P02": {...}, ...}
```

All {N} packets, `score` is `kept` or `not`, `rule` is the deciding rule id (or `none`).

**When finished, reply with exactly one line, `done: <n> packets scored`, and nothing else. Don't include any scores or findings in your reply.** The results will be read later by someone else.
