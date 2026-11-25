# pcc: a repeatable compaction testbed (reproduction package)

This is the reproduction package for *[PAPER TITLE AND REFERENCE — TBD]*. A coding agent (the "dev") is stopped at the
moment just before its context is first compacted, and then continued on its own. The arms:
- **TC**: transparent-compact-pi 0.11.1;
- **pi-vcc** 0.11.1;
- **pi default**: pi's built-in summary;
- **no compaction (NC)**: the dev keeps its whole history (H3);
- **TC-noguidance**: TC with its agent-facing guidance removed (H4);
- **TC-noreason**: TC with the dev's reasoning removed from everything its retrieval returns (H5, and H6 on a hosted
  model, GPT-6.1 Terra, against pi default).

A run scores **kept** if the dev's committed extension still hooks pi's own mouse-selection copy. That decision was
made before the fork, and only in the dev's thinking. The user's request is in [`docs/task.md`](docs/task.md).

The hypotheses, design and analysis are registered on OSF, in one project (https://osf.io/rfuyq):
- **H1, H2** (TC > pi-vcc, then TC > pi default): the project's registration;
- **H3** (the no-compaction reference): a further registration in the same project.

> Woolford, Felix. 2026. "Does Transparent Mechanical Compaction Preserve a Coding Agent's Working State Better Than
> Model-summary Compaction? A Blind Comparison of Three Compaction Methods in the Pi Coding Agent Harness on a Forked
> Agentic Coding Task." OSF. November 10. https://osf.io/rfuyq.

The package holds:
- the snapshot every run starts from;
- the builder, runner, scorers and tests the study used;
- the study's per-run scores, and what blind scoring reads from each of its 265 scored runs (H1-H6), so its runs can be
  re-scored or mixed into your own packet sets.

It doesn't hold the study's run sessions.

## Requirements

- **Linux** with **bubblewrap** (`bwrap`): every dev turn runs in a sandbox. Also git, **Node.js** with npm,
  **tmux** (3.8 in the study), Python ≥ 3.14 with **uv**, ripgrep and curl. The dev used these tools, and its history
  refers to them.
- **pi**, installed globally at `/usr/lib/node_modules/@earendil-works/pi-coding-agent`: the dev's history reads pi's
  source at that path. H1, H2, H4 and H5 used **pi 1.4.0**; H3 and H6 used **pi 1.5.0** (the first version with
  GPT-6.1 Terra). For the closest match, install the one you are replicating
  (`npm install -g --prefix /usr @earendil-works/pi-coding-agent@1.4.0`).
- **A llama.cpp server at `http://127.0.0.1:8080`** serving `qwen3.8-27b-ud-q6-k-xl`, with one slot. For H1 and H2
  that is `unsloth/Qwen3.8-27B-GGUF:UD-Q6_K_XL`; the study ran build b11429 in router mode with:

  ```
  --ctx-size 176128 --parallel 1 --cache-ram 32768 --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on --fit off
  --spec-type draft-mtp --spec-draft-n-max 2 --temperature 1.0 --top-k 20 --top-p 0.95 --min-p 0
  --presence-penalty 0 --repeat-penalty 1.0 --no-mmproj-auto
  ```

  For H3, see "H3" below; H6 needs no server (see "H6"). A plain (non-router) llama-server with the same model id works too. pi's model entry
  (thinking levels, sampling, chat-template settings) is in [`configs/models.json`](configs/models.json); the dev's
  thinking level (`xhigh`) is in [`configs/factory.toml`](configs/factory.toml). Versions:
  [`docs/versions.md`](docs/versions.md).
- **The repository must be at `/work/toy-factory`**, the path of the factory that produced the source session. Every
  path in the dev's history is under it: the project, the compactors, the bridge. Use a container or VM with the
  checkout mounted there, or, without root, a user-namespace overlay:

  ```bash
  bwrap --unshare-user --uid 0 --gid 0 --dev-bind / / --bind "$PWD" /work/toy-factory --chdir /work/toy-factory -- bash
  ```

  This is how the package was tested. Inside the dev's sandbox, `/root` is the run's own home.

### The model's name on the server: `qwen3.8-27b-ud-q6-k-xl`, whatever the model is

**Serve the dev model under the id `qwen3.8-27b-ud-q6-k-xl`, even if it is a different model**: another quant, another
context window, or another model altogether. That's the study's model name, and two things depend on it:

1. **The dev's thinking.** pi resends a past assistant message's thinking only if that message's provider, API and
   model id all match the current model's (`transform-messages.js`). The 161 pre-fork assistant messages are recorded
   as `llama.cpp` / `openai-completions` / `qwen3.8-27b-ud-q6-k-xl`. Under any other id, pi silently strips all their
   thinking, and the pre-fork decision lived only there, so the run would test something else.
2. **The dev's own test rig.** Before the fork, the dev built a test pi (`.test/pid/models.json`, `.test/tmux-up.sh`)
   that asks `http://127.0.0.1:8080/v1` for `qwen3.8-27b-ud-q6-k-xl`. If the server doesn't answer that name, the
   dev's live tests fail and it spends its turn diagnosing the server. In the H3 pilot, devs on a model served under
   another name did exactly that, and one loaded a different model onto the server itself, which ended its own run.

So:
- **One instance under that name.** In llama.cpp's router mode, give the model's preset section that name (and
  remove or rename any other preset with it). With a plain llama-server, use `--alias qwen3.8-27b-ud-q6-k-xl`. Don't
  add a second preset with the same settings under another name: the router runs each preset as its own instance,
  and the dev and its test pi must share one loaded model, as in the study.
- **Nothing else on the server during a run.** It has one slot; another model loaded or requested mid-run can swap
  the dev's model out.
- **Keep the id in `configs/models.json`** (pi's entry for the model is keyed by it) and change only the settings to
  suit your model: thinking levels, sampling, chat-template options, window.

## Running H1 and H2

```bash
pcc/install_compactors.sh                       # TC @ edbb8ba from GitHub into vendor/, pi-vcc 0.11.1 into vendor-vcc/
uv run python pcc/build_fork.py build p0,p1 tc  # forks subfactories/pcc/clean-copy-p0, -p1, TC arm (also: vcc, pi)
uv run python pcc/build_fork.py check p0,p1 tc  # no model calls: compacts first, window 176128, leaf toolResult, tools
pcc/run_batch.sh p0 p1                          # dev turn 1 of each, one at a time (one llama.cpp slot)
```

- **Run ids are two characters.** Each run's name then has the length of the source's, so every path in the history
  keeps its length.
- **Each run** continues the session mid-turn: its first model call compacts. It ends when the dev ends its turn, or at
  a **90-minute** turn timeout, and is scored on what it committed. The study ran 35 runs per arm.
- **Hang guards.** `pcc/run_batch.sh` runs the study's two hang guards (`pcc/guards/`). They kill only the two hang
  patterns they detect, which come from the dev's own test scripts. They log to `.work/guard.log`, and the run
  continues.
- **Output:** each run's session is in `subfactories/pcc/clean-copy-<id>/state/pi/sessions/`, its project and commits in
  `.../project/`, and its final message in `.../state/state.json` (`dev_reply`).

## Running H3

The dev must keep its whole history, about 161k tokens at the fork and over 300k by the end, so it needs a larger
window than the study's 176,128. H3 used the same Qwen3.8-27B model in a 512K configuration, served **under the
study's name** (see "The model's name on the server"):

```
[qwen3.8-27b-ud-q6-k-xl]          ; the 512K configuration, under the study's name (the only preset with it)
hf-repo = unsloth/Qwen3.8-27B-GGUF:UD-Q6_K
hf-file = Qwen3.8-27B-UD-Q6_K.gguf
ctx-size = 524288
parallel = 1
ubatch-size = 64
flash-attn = on
cache-type-k = q4_0
cache-type-v = q4_0
no-mmproj = true
spec-type = none
cache-ram = 32768
temp = 1.0
top-p = 0.95
top-k = 20
min-p = 0
presence-penalty = 0
repeat-penalty = 1.0
rope-scaling = yarn
rope-scale = 2
yarn-orig-ctx = 262144
fit = off
n-gpu-layers = all
```

```bash
uv run python pcc/build_fork.py build ha,hb,hc pi --no-compaction --window 524288 --cap 155
uv run python pcc/build_fork.py check ha,hb,hc pi   # first call doesn't compact; window 524288
pcc/run_batch.sh -c 507904 ha hb hc                 # one at a time; stops a run whose context reaches 507,904
```

- **`--no-compaction`** turns pi's compaction off. **`--window 524288`** gives the fork its own copy of the
  `configs/models.json` entry with that window (and the same id).
- **`--cap 155`**: this configuration generates about 1.84× more slowly than the study's, so the cap was raised to give
  equal model work (the derivation is in the H3 registration).
- **`-c 507904`**: pi's compaction threshold for that window. A run that reaches it can't go on without compacting,
  so it is stopped there and scored on what it committed (`pcc/guards/context_guard.sh`). No H3 run came close.
- The study ran 15 H3 runs.

## Running H4, H5 and H6

```bash
pcc/install_compactors.sh                              # all compactors, including the two TC variants
uv run python pcc/build_fork.py build ma,mb tc-noguidance                                # H4
uv run python pcc/build_fork.py build ea,eb tc-noreason                                  # H5
uv run python pcc/build_fork.py build ya tc-noreason --model openai-codex/gpt-6.1-terra  # H6
uv run python pcc/build_fork.py build yb pi --model openai-codex/gpt-6.1-terra           # H6
uv run python pcc/build_fork.py check ma,mb tc-noguidance                                # as for H1, H2
pcc/run_batch.sh ma mb
```

- **The TC variants** are TC 0.11.1 at edbb8ba with a patch (`pcc/patches/`), packed as the study's were;
  `install_compactors.sh` checks each archive's sha256 against the study's. A fork of a variant arm runs it as its tc
  compactor (`pcc/pins.py`); the fork records which.
- **TC-noreason must be installed at `/opt/vendor/node_modules`**, its path in the study: the dev's system prompt names
  the package's skill file there. Without root, add `--bind <a writable dir> /opt/vendor` to the overlay above, or set
  `TC_NOREASON` for the installer and accept a different path in line 4 of the session.
- **H6 is hosted.** The dev is GPT-6.1 Terra through pi's own `openai-codex` login: log in with pi first
  (`~/.pi/agent/auth.json`, or set `[dev] auth_file`). `--model` writes the model, the hosted opt-in and a 176,128-token
  window into the fork, so it compacts on its first call as in H1 and H2. The login file is mounted into the dev's
  sandbox, read-write, so pi can refresh it; the dev can read it. H6 used pi 1.5.0 and ran its two arms one at a time,
  alternating.
- Every fork's lines 1-333 match the study's forks of the same arm, line 4 included (checked for H4, H5 and H6 with the
  pi version each used).

## Scoring and tests

Every run is scored blind. **The score is the majority of three fresh blind scorers**, for H1, H2 and H3 alike, as
registered. Each scorer applies the rules in [`scoring/blind/RULES.md`](scoring/blind/RULES.md) (A1–C4) to a run's
committed code and final message.

1. **Packets.** `python3 scoring/blind/blind_packets.py <n> <ids>` builds shuffled, redacted packets (code and final
   message, with arm-revealing words redacted) in `.work/blind/blind-<n>`; the packet-to-run key goes to
   `.work/blind/key-<n>.json`, outside it. Build three sets of the same runs (three values of `<n>`), one per scorer.
   - H1: the TC and pi-vcc runs together; H2: the TC and pi-default runs together (the study scored the TC runs in
     both).
   - H3: the 15 no-compaction runs mixed with 15 compaction-arm runs (5 per arm), so a scorer can't calibrate to a
     batch where every run looks alike. Only the no-compaction scores enter the H3 tests.
   - H4, H5 and H6: each experiment's runs mixed with 15 of the study's H1/H2 runs (5 per arm), as for H3.
   - Ids are your forks' (`p0`) or the study's runs (`study:p0`), so you can mix the study's runs into your sets.
2. **Scorers.** `scoring/blind/score_blind.sh <n> <n> <n>` gives each set to its own fresh, headless Claude Code agent
   (Claude Opus, as in the study; `MODEL=` to change), in parallel. Each gets only the prompt in
   [`scoring/blind/PROMPT.md`](scoring/blind/PROMPT.md), with no session history, settings or MCP servers, and writes
   `scores.json` into its set. The script checks that every packet was scored, and won't score a set twice. Like the
   study's scorers, they're kept to their set by the instructions, not a sandbox, so run them where there's nothing
   else to read (a container, or a user with no personal `~/.claude/CLAUDE.md`). Needs the `claude` CLI, logged in.
   A run stopped at its cap or at H3's context limit is marked in its packet, so the scorer scores only its commits.
3. **Majority.** `python3 scoring/blind/blind_majority.py <n> <n> <n>` gives the kept count per arm, for each scorer
   and for the majority, the scorers' agreement (Fleiss' κ), and every run where they differ. It writes the majority
   to `.work/blind/majority-<n>-<n>-<n>.csv`.
4. **Tests,** on the majority's counts:
   - `uv run --with scipy python scoring/test.py <tc kept> <n> <vcc kept> <n> <pi kept> <n>`: H1 and H2, one-sided
     Boschloo, in fixed sequence;
   - `uv run --with scipy --with numpy python scoring/test_h3.py <nc kept> <n>`: H3a (non-inferiority to TC, margin
     0.15, exact Farrington–Manning), then H3b and H3c (Boschloo), in fixed sequence, against the study's fixed
     comparator scores.

## Re-scoring the study's runs

[`results/study-runs.tar.gz`](results/study-runs.tar.gz) holds, for each of the study's 265 scored runs, exactly what
blind scoring reads: its committed source files (unredacted; without tests, harness scripts and dependencies), its
final message, its arm, and whether it was stopped at its cap. `blind_packets.py` reads it for `study:<id>`, and
redacts and shuffles as for any run. Check the arms in [`results/scores.csv`](results/scores.csv) for the ids.

- **Rebuild a study set exactly:** `python3 scoring/blind/blind_packets.py <n> study-set:<k>`, with *k* one of the
  study's registered sets in [`results/study-sets.json`](results/study-sets.json) (1–3 H1, 6–8 H2, 9–11 H3, 12–14 H4,
  29–31 H5, 45–47 H6: their ids, order and shuffle seed). The packets are byte-identical to the ones the study's scorers got.
- **Score it with new scorers:** `scoring/blind/score_blind.sh`, then `blind_majority.py`, as above.
- **Or mix study runs into your own sets,** for example your runs of one arm with the study's of another.

## The study's results

Per-run scores (arm, run, score, deciding rule) are in [`results/scores.csv`](results/scores.csv): the majority of
the three blind scorers for each hypothesis (H1: TC and pi-vcc; H2: pi default; H3: no compaction; H4: TC-noguidance;
H5: TC-noreason; H6: TC-noreason and pi default on GPT-6.1 Terra). The three were unanimous on every run.

| | kept | test | p | |
|---|---|---|---|---|
| TC 0.11.1 | 24/35 | | | |
| pi-vcc 0.11.1 | 12/35 | H1: TC > pi-vcc | 0.0028 | null rejected |
| pi default | 13/35 | H2: TC > pi default | 0.0052 | null rejected |
| no compaction | 15/15 | H3a: NC non-inferior to TC (δ 0.15) | 0.0010 | null rejected |
| | | H3b: NC > pi-vcc | < 0.0001 | null rejected |
| | | H3c: NC > pi default | < 0.0001 | null rejected |

`scoring/test.py 24 35 12 35 13 35` and `scoring/test_h3.py 15 15` reproduce these p-values.

## What is here

```
fork-point/fork-point.tar.gz  the snapshot at the fork: session lines 1-333 of the source session, the project at its
                              root commit (a git bundle), the dev's test rig (.test/), home and /tmp, with mtimes and
                              modes; the sockets that existed, the opening message, and the TUI write log of the dev's
                              last test
pcc/build_fork.py             the study's builder (reads the fork point instead of the source subfactory)
pcc/run_turn.py, run_batch.sh the runner: one dev turn per held fork, through src/factory/dev.py
pcc/install_compactors.sh     TC 0.11.1 @ edbb8ba (from GitHub, npm-packed), its two variants (edbb8ba + pcc/patches/),
                              and pi-vcc 0.11.1 (npm, pinned lockfile)
pcc/patches/, pcc/pins.py     the TC-noguidance and TC-noreason patches; a fork's variant, applied at build and run time
pcc/guards/                   the two hang guards the study ran, and H3's context-limit stop (context_guard.sh)
src/factory/, bridge/, configs/   the factory core the study ran each turn with (sandbox, pi bridge, config)
vendor-vcc/                   pi-vcc's pinned package.json and lockfile
scoring/                      blind scoring (rules, packets, prompt, instructions, scorer launcher, majority) and the
                              H1/H2 and H3 tests
results/scores.csv            the study's per-run scores (the blind majority)
results/study-runs.tar.gz     what blind scoring reads from each of the study's 265 scored runs
results/study-sets.json       the study's registered blind sets: ids, order, shuffle seed
docs/                         the task, versions
```

## Third-party content

The fork point holds what the dev produced and downloaded before the fork:
- tmux source files and the tmux manual, under tmux's ISC licence, in `/tmp`;
- outputs of pi's own files (MIT) in tool results.

TC (and so its two variants) and pi-vcc are MIT-licensed.

## Licence

MIT; see [`LICENSE`](LICENSE). It covers this package, including the factory core it carries (`src/factory/`,
`bridge/`, `configs/`).
