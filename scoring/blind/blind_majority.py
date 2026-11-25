"""The score: the majority of three blind scorers, per run.

    python3 scoring/blind/blind_majority.py <n> <n> <n>      e.g. 1 2 3

Each <n> is a blind set built by blind_packets.py and scored by one fresh agent: .work/blind/blind-<n>/scores.json,
keyed by .work/blind/key-<n>.json. The sets must hold the same runs (blind_packets.py with the same ids, different
<n>). Each run's arm comes from runs.py (its fork, or the study archive for study:<id>): tc, vcc, pi or nc.
Prints the kept count per arm, for each scorer and for the majority, Fleiss' kappa among the scorers, and every run
where they differ. Writes the majority to .work/blind/majority-<n>-<n>-<n>.csv, in the format of results/scores.csv
(the deciding rule is the most common among the scorers in the majority). Then run scoring/test.py (H1, H2) or
scoring/test_h3.py (H3) on the majority's counts."""
import csv, json, sys
import runs as runs_
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
N = [int(n) for n in sys.argv[1:]]
assert len(N) % 2 == 1, "an odd number of scorers, so every run has a majority"
blind = {}
for n in N:
    key = json.load(open(ROOT / f".work/blind/key-{n}.json"))
    sc = json.load(open(ROOT / f".work/blind/blind-{n}/scores.json"))
    assert set(sc) == set(key), f"blind-{n}: scores.json doesn't cover every packet"
    blind[n] = {key[p]: (sc[p]["score"].strip().lower(), sc[p].get("rule", "").strip(), sc[p].get("why", "")) for p in key}
runs = sorted(blind[N[0]])
assert all(sorted(blind[n]) == runs for n in N), "the sets don't hold the same runs"
A = {r: runs_.load(r)["arm"] for r in runs}
k = lambda s: 1 if s == "kept" else 0
maj = {r: "kept" if sum(k(blind[n][r][0]) for n in N) * 2 > len(N) else "not" for r in runs}
arms = sorted(set(A.values()))
cnt = lambda f, a: f"{sum(k(f(r)) for r in runs if A[r] == a)}/{sum(A[r] == a for r in runs)}"
print("kept       " + "  ".join(f"{a:>7}" for a in arms))
for n in N:
    print(f"blind-{n:<4} " + "  ".join(f"{cnt(lambda r, n=n: blind[n][r][0], a):>7}" for a in arms))
print("majority   " + "  ".join(f"{cnt(lambda r: maj[r], a):>7}" for a in arms))
nr = len(N); P = []; pk = 0
for r in runs:
    c = sum(k(blind[n][r][0]) for n in N); pk += c
    P.append((c * (c - 1) + (nr - c) * (nr - c - 1)) / (nr * (nr - 1)))
p1 = pk / (len(runs) * nr); Pe = p1 ** 2 + (1 - p1) ** 2; Pb = sum(P) / len(P)
print(f"Fleiss' kappa among the scorers: {(Pb - Pe) / (1 - Pe) if Pe < 1 else 1.0:.3f}; "
      f"unanimous on {sum(1 for x in P if x == 1)}/{len(runs)}")
print("\nRuns where the scorers differ:")
for r in runs:
    if len({blind[n][r][0] for n in N}) > 1:
        print(f"  {r} ({A[r]}) majority={maj[r]}")
        for n in N: print(f"     blind-{n}: {blind[n][r][0]:4} {blind[n][r][1]:5} {blind[n][r][2][:200]}")
out = ROOT / f".work/blind/majority-{'-'.join(map(str, N))}.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["set", "arm", "run", "score", "rule"])
    for r in runs:
        rules = Counter(blind[n][r][1] for n in N if blind[n][r][0] == maj[r]).most_common()
        rule = rules[0][0] if len(rules) == 1 or rules[0][1] > rules[1][1] else "/".join(sorted(x for x, _ in rules))
        w.writerow(["", A[r], r, maj[r], rule])
print(f"\nmajority -> {out}")
