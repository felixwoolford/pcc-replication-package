"""H3 tests, fixed at registration (the H3 registration on OSF; the study's test, unchanged but for this docstring's
first line and the usage line). The no-compaction (NC) keep count is compared with the study's
final scores: TC 0.11.1 24/35, pi-vcc 12/35, pi default 13/35. Fixed sequence, each one-sided at alpha = 0.05:
  H3a  NC non-inferior to TC 0.11.1 with margin 0.15: H0 p_NC <= p_TC - 0.15. Exact unconditional test with the
       Farrington-Manning score statistic; the p-value is maximised over the nuisance p_TC on a 0.0025 grid.
  H3b  NC > pi-vcc        Boschloo exact (as H1/H2)
  H3c  NC > pi default    Boschloo exact
A later hypothesis is tested only if every earlier null was rejected.
   uv run --with scipy --with numpy python scoring/test_h3.py <NC kept> <NC n>"""
import sys

import numpy as np
from scipy.stats import binom, boschloo_exact

TC, VCC, PI, N = 24, 12, 13, 35
DELTA, ALPHA = 0.15, 0.05


def fm_z(x1: int, n1: int, x0: int, n0: int, d: float) -> float:
    """Farrington-Manning score statistic for H0: p1 - p0 = -d (1 = NC, 0 = TC), with the restricted MLE."""
    p1, p0 = x1 / n1, x0 / n0
    theta = n0 / n1
    a = 1 + theta
    b = -(1 + theta + p1 + theta * p0 - d * (theta + 2))
    c = d * d - d * (2 * p1 + theta + 1) + p1 + theta * p0
    dd = p1 * d * (1 - d)
    v = b**3 / (27 * a**3) - b * c / (6 * a * a) + dd / (2 * a)
    u = np.sign(v) * np.sqrt(max(b * b / (9 * a * a) - c / (3 * a), 0))
    w = (np.pi + np.arccos(np.clip(v / u**3, -1, 1))) / 3 if u != 0 else 0
    r1 = 2 * u * np.cos(w) - b / (3 * a)
    r0 = r1 + d
    se = np.sqrt(max(r1 * (1 - r1) / n1 + r0 * (1 - r0) / n0, 1e-12))
    return (p1 - p0 + d) / se


def ni_pvalue(x1: int, n1: int, x0: int, n0: int, d: float) -> float:
    z = fm_z(x1, n1, x0, n0, d)
    Z = np.array([[fm_z(i, n1, j, n0, d) for j in range(n0 + 1)] for i in range(n1 + 1)])
    tail = Z >= z - 1e-9
    best = 0.0
    for p0 in np.arange(d, 1 + 1e-9, 0.0025):
        pr = np.outer(binom.pmf(range(n1 + 1), n1, p0 - d), binom.pmf(range(n0 + 1), n0, p0))
        best = max(best, pr[tail].sum())
    return best


def main() -> None:
    k, n = int(sys.argv[1]), int(sys.argv[2])
    tests = [
        (f"H3a  NC non-inferior to TC (margin {DELTA})", lambda: ni_pvalue(k, n, TC, N, DELTA)),
        ("H3b  NC > pi-vcc", lambda: boschloo_exact([[k, n - k], [VCC, N - VCC]], alternative="greater", n=64).pvalue),
        ("H3c  NC > pi default", lambda: boschloo_exact([[k, n - k], [PI, N - PI]], alternative="greater", n=64).pvalue),
    ]
    print(f"NC {k}/{n} = {k / n:.3f}; TC {TC}/{N}, pi-vcc {VCC}/{N}, pi default {PI}/{N}")
    go = True
    for name, p in tests:
        if not go:
            print(f"{name}: not tested (an earlier null was not rejected)")
            continue
        pv = p()
        go = pv < ALPHA
        print(f"{name}: p = {pv:.4f} -> {'reject H0' if go else 'do not reject H0'}")


if __name__ == "__main__":
    main()
