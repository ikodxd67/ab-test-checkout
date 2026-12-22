import numpy as np
import pytest
from scipy import stats as sp

from abtest import stats

rng = np.random.default_rng(1)


def test_prop_test_matches_chi2():
    e = stats.prop_test(400, 1000, 450, 1000)
    chi2 = sp.chi2_contingency([[400, 600], [450, 550]], correction=False)
    assert e.p == pytest.approx(chi2.pvalue)
    assert e.low < e.diff == pytest.approx(0.05) and e.diff < e.high


def test_mean_test_matches_scipy():
    a, b = rng.lognormal(size=300), rng.lognormal(0.2, 1.5, size=500)
    want = sp.ttest_ind(b, a, equal_var=False)
    ci = want.confidence_interval()
    e = stats.mean_test(a, b)
    assert (e.p, e.low, e.high) == pytest.approx((want.pvalue, ci.low, ci.high))


def test_sample_size_gives_promised_power():
    n = stats.sample_size(0.40, 0.02)
    assert n == 9490
    a, b = rng.binomial(n, 0.40, 4000), rng.binomial(n, 0.42, 4000)
    power = np.mean([stats.prop_test(x, n, y, n).p < 0.05 for x, y in zip(a, b)])
    assert power == pytest.approx(0.80, abs=0.03)


def test_srm():
    assert stats.srm(5000, 5000) == 1
    assert stats.srm(5200, 4800) < 0.001


def test_cuped_keeps_mean_and_cuts_variance():
    x = rng.normal(size=5000)
    y = 3 + x + rng.normal(size=5000)
    z = stats.cuped(y, x)
    assert z.mean() == pytest.approx(y.mean())
    assert z.var() == pytest.approx(y.var() * (1 - np.corrcoef(x, y)[0, 1] ** 2))


def test_holm_known_example():
    assert stats.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_bootstrap_agrees_with_welch():
    a, b = rng.normal(0, 1, 2000), rng.normal(0.2, 1, 2000)
    e = stats.mean_test(a, b)
    assert stats.bootstrap(a, b, rng) == pytest.approx((e.low, e.high), abs=0.015)
