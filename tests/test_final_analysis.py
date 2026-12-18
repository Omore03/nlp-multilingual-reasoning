"""Statistics in scripts/final_analysis.py checked against brute-force enumeration."""
from itertools import product
from math import comb
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import final_analysis as A  # noqa: E402


def brute_wilcoxon(d):
    d = [x for x in d if x != 0]
    a = sorted(abs(x) for x in d)
    rank = {v: (a.index(v) + 1 + len(a) - a[::-1].index(v)) / 2 for v in set(a)}
    r = [rank[abs(x)] for x in d]
    w = sum(ri for ri, x in zip(r, d) if x > 0)
    mu = sum(r) / 2
    sims = [sum(ri for ri, s in zip(r, signs) if s) for signs in product([0, 1], repeat=len(r))]
    return sum(1 for s in sims if abs(s - mu) >= abs(w - mu) - 1e-9) / len(sims)


@pytest.mark.parametrize('d', [[1, 2, 3, -4], [3, 3, -3, 6, 6, 0, 9, -1], [1, 1, 1, 1, 1], [-2, 4, -6, 8, 2, 2, -4, 1, 3, 3]])
def test_wilcoxon_matches_enumeration(d):
    assert A.wilcoxon_exact(d)['p'] == pytest.approx(brute_wilcoxon(d))


def test_mcnemar_and_holm():
    assert A.mcnemar(0, 0) == 1.0
    assert A.mcnemar(20, 0) == pytest.approx(2 / 2 ** 20)
    assert A.mcnemar(5, 1) == pytest.approx(2 * (comb(6, 0) + comb(6, 1)) / 64)
    assert A.holm([0.01, 0.04, 0.03, 0.5]) == pytest.approx([0.04, 0.09, 0.09, 0.5])


def test_cluster_bootstrap_is_deterministic_and_brackets_mean():
    d, c = [1, 0, 2, -1, 1, 1], ['a', 'a', 'b', 'c', 'd', 'd']
    lo, hi = A.cluster_bootstrap(d, c)
    assert lo <= sum(d) / len(d) <= hi and A.cluster_bootstrap(d, c) == [lo, hi]
