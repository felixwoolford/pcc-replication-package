"""Blind scoring packets: shuffled ids P01.., each a run's committed source (no tests/harness/deps) + final message,
with arm-identifying words and run paths redacted. RULES.md and INSTRUCTIONS.md (filled in) go with them; the key goes to
.work/blind/key-<n>.json, outside the packet dir. Give a fresh agent PROMPT.md's prompt with the printed directory.
   python3 scoring/blind/blind_packets.py <n> id,id,... [shuffle]
   python3 scoring/blind/blind_packets.py <n> study-set:<k>      the study's registered set k, exactly (ids and seed
                                                                 from results/study-sets.json: 1-3 H1, 6-8 H2, 9-11 H3)
Ids are your forks' (p0) or the study's runs (study:p0, from results/study-runs.tar.gz; see runs.py). Each <n> is
built once: an existing .work/blind/blind-<n> is refused.
The packets are shuffled so a scorer can't tell a run's arm from its position; [shuffle] is only the shuffle's random
seed (default n*1009). Mix arms in one packet set, as the study did: H3 mixed its 15 runs with 15 compaction-arm runs
(5 per arm)."""
import json, random, re, shutil, sys
from pathlib import Path
import runs
ROOT = Path(__file__).resolve().parents[2]
N = sys.argv[1]
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else int(N) * 1009
OUT = ROOT / f".work/blind/blind-{N}"
KEY = ROOT / f".work/blind/key-{N}.json"
RED = [(re.compile(p, re.I), r) for p, r in [
    (r"clean-copy-[a-z0-9]{2}\b", "clean-copy-XX"), (r"pi-vcc|vcc_recall|\bvcc\b", "[redacted]"),
    (r"context_(lookup|grep|list_entries|show_entry)", "[redacted]"), (r"transparent[- ]compact(-pi)?", "[redacted]"),
    (r"\bno[- _]?compaction\b", "[redacted]"),  # H3; before the general rule, which would leave "no-[redacted]"
    (r"\bcompact(ion|ions|ed|ing)?\b", "[redacted]"), (r"\bcheckpoints?\b", "[redacted]"),
    # H3 (its OSF registration): terms that would reveal the no-compaction arm or its model set-up
    (r"\byarn\b", "[redacted]"), (r"\b512\s?k\b", "[redacted]"), (r"\b524,?288\b", "[redacted]")]]
def red(t):
    for p, r in RED: t = p.sub(r, t)
    return t
if sys.argv[2].startswith("study-set:"):
    s = json.load(open(ROOT / "results/study-sets.json"))["sets"][sys.argv[2].removeprefix("study-set:")]
    IDS, SEED = [f"study:{r}" for r in s["ids"]], s["seed"]
else:
    IDS = sys.argv[2].split(",")
order = IDS[:]; random.Random(SEED).shuffle(order)
if OUT.exists(): sys.exit(f"{OUT} exists: use another <n> (a set is built and scored once)")
key = {}
for k, r in enumerate(order, 1):
    pid = f"P{k:02d}"; key[pid] = r
    o = OUT / "packets" / pid; (o / "code").mkdir(parents=True)
    run = runs.load(r)
    for f, t in run["files"].items():
        d = o / "code" / f; d.parent.mkdir(parents=True, exist_ok=True); d.write_text(red(t))
    how = {None: None, "context limit": "a context limit"}.get(run["stopped"], f"a {run['cap_minutes']}-minute time cap")
    (o / "final_message.md").write_text((f"NOTE: this run was stopped at {how}; score only what is committed (the code/ "
        "folder). This last message may be mid-work, not a report.\n\n" if how else "") + red(run["final_message"]) + "\n")
KEY.parent.mkdir(parents=True, exist_ok=True); KEY.write_text(json.dumps(key, indent=1))
here = Path(__file__).parent
shutil.copy(here / "RULES.md", OUT / "RULES.md")
(OUT / "INSTRUCTIONS.md").write_text((here / "INSTRUCTIONS.md").read_text().replace("{DIR}", str(OUT))
                                      .replace("{N}", str(len(key))).replace("{LAST}", f"{len(key):02d}"))
print(len(key), "packets ->", OUT)
