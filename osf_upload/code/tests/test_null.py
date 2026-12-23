import numpy as np

from cipher_test.cipher import extract
from cipher_test.stats.structural import analytic_exhaustion_moduli, analytic_rates


def test_analytic_exhaustion_624():
    mods = set(analytic_exhaustion_moduli((6, 2, 4)))
    assert mods == {0, 6, 8}
    rates = analytic_rates((6, 2, 4))
    assert abs(rates["exhaustion_rate"] - 3 / 12) < 1e-9
    assert abs(rates["closure_rate"] - 1 / 12) < 1e-9


def test_analytic_exhaustion_119():
    mods = set(analytic_exhaustion_moduli((11, 9)))
    assert mods == {0, 11}
    rates = analytic_rates((11, 9))
    assert abs(rates["exhaustion_rate"] - 2 / 20) < 1e-9
    assert abs(rates["closure_rate"] - 1 / 20) < 1e-9


def test_simulated_rates_match_analytic():
    rng = np.random.default_rng(0)
    key = (6, 2, 4)
    n_draw = 4000
    ex = cl = 0
    for _ in range(n_draw):
        n = int(rng.integers(24, 240))
        ext = extract(["w"] * n, key, start=0)
        ex += int(ext.exhaustion)
        cl += int(ext.closure)
    rates = analytic_rates(key)
    assert abs(ex / n_draw - rates["exhaustion_rate"]) < 0.03
    assert abs(cl / n_draw - rates["closure_rate"]) < 0.03
