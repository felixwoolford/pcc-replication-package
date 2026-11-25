"""The registered H1/H2 tests (OSF): one-sided Boschloo exact tests on kept
vs not, alpha = 0.05, fixed sequence (H2 only if H1's null is rejected; both use the same TC runs).

    uv run --with scipy python scoring/test.py 24 35 12 35 13 35    # TC kept/n, pi-vcc kept/n, pi default kept/n

The study: TC 24/35, pi-vcc 12/35, pi default 13/35 -> H1 p = 0.0028, H2 p = 0.0052. (scipy boschloo_exact; the study
ran it with n=64 or n=128 sampling points, which gives the same p to 4 places here.)
"""
import sys

from scipy.stats import boschloo_exact

tc, ntc, vcc, nvcc, pi, npi = (int(x) for x in sys.argv[1:7])


def p(a: int, na: int, b: int, nb: int) -> float:
    return boschloo_exact([[a, b], [na - a, nb - b]], alternative="greater", n=64).pvalue


p1 = p(tc, ntc, vcc, nvcc)
print(f"H1 (TC > pi-vcc):     {tc}/{ntc} vs {vcc}/{nvcc}, one-sided Boschloo p = {p1:.4f} -> "
      f"{'null rejected' if p1 < 0.05 else 'not rejected'}")
if p1 < 0.05:
    p2 = p(tc, ntc, pi, npi)
    print(f"H2 (TC > pi default): {tc}/{ntc} vs {pi}/{npi}, one-sided Boschloo p = {p2:.4f} -> "
          f"{'null rejected' if p2 < 0.05 else 'not rejected'}")
else:
    print("H2 not tested (fixed sequence: H1's null was not rejected)")
