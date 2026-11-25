# Versions

## Compactors
| arm | package | version | source |
|---|---|---|---|
| TC | `@foliox/transparent-compact-pi` | 0.11.1 | git commit **edbb8ba** of github.com/felixwoolford/transparent-compact-pi (now on `master`), npm-packed. The repo's `0.11.1` tag is one commit later (`6a48ed8`, a README rewrite only). |
| pi-vcc | `@sting8k/pi-vcc` | 0.11.1 | npm release 0.11.1 (registry tarball; the package records no commit; repo github.com/sting8k/pi-vcc) |
| pi default | built into pi | (pi's version, below) | no extension |
| TC-noguidance | `@foliox/transparent-compact-pi` | 0.11.1-opaque.0 | edbb8ba + `pcc/patches/tc-noguidance.diff`, npm-packed; archive sha256 `479401a632512fa8a8501772bd1c4cbb8220588c399fd0ed3deaf1eedf712cc5` |
| TC-noreason | `@foliox/transparent-compact-pi` | 0.11.1-noreason.2 | edbb8ba + `pcc/patches/tc-noreason.diff`, npm-packed; archive sha256 `a18d3c6c0a7dc29e880a48387fc84a6362a628b9d2f8c2a5c91944303084ad43`; installed at `/opt/vendor/node_modules` |

**The matching version numbers (0.11.1) are a coincidence.** TC and pi-vcc are unrelated, by different authors.

## Harness and model
| | H1, H2 (TC, pi-vcc, pi default) | H3 (no compaction) |
|---|---|---|
| harness | pi (`@earendil-works/pi-coding-agent`) **1.4.0** | pi **1.5.0** |
| dev model | Qwen3.8-27B, **UD-Q6_K_XL** quant, local llama.cpp (b11429, router mode), KV cache q8_0, MTP speculative decoding | Qwen3.8-27B, **UD-Q6_K** quant, local llama.cpp (b11429, router mode), KV cache q4_0, YaRN rope scaling ×2 over the native 262,144, no speculative decoding |
| model name on the server | `qwen3.8-27b-ud-q6-k-xl` | **`qwen3.8-27b-ud-q6-k-xl`** (the 512K configuration served under the study's name; see the README) |
| sampling | temperature 1.0, top-p 0.95, top-k 20, min-p 0, presence 0, repeat 1.0 | the same |
| thinking | xhigh | xhigh |
| context window | **176,128** tokens | **524,288**, compaction off |
| compaction threshold | 176,128 − 16,384 reserve = 159,744; the fork's first call (161,384 tokens) compacts at once | none; a run reaching 507,904 (524,288 − 16,384) is stopped |
| turn cap | 90 minutes | **155 minutes** (the model generates about 1.84× more slowly) |
| runs | 35 per arm, one at a time on one GPU | 15, one at a time on one GPU |

| | H4 (TC-noguidance), H5 (TC-noreason) | H6 (TC-noreason, pi default) |
|---|---|---|
| harness | pi **1.4.0** | pi **1.5.0** |
| dev model | as H1, H2 | **GPT-6.1 Terra** (`openai-codex/gpt-6.1-terra`), hosted, through pi's own login |
| thinking | xhigh | xhigh |
| context window | 176,128 tokens | **176,128** (set in each fork), so the fork's first call compacts at once, as in H1, H2 |
| turn cap | 90 minutes | 90 minutes |
| runs | H4 35, H5 70, one at a time on one GPU | 20 per arm, one at a time, the arms alternating |
