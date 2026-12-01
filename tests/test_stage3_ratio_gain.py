import numpy as np
from hals_studio.process_engine.stage3_optimize_she_settings import (
    calc_internal_external_ratio, mean_field_ratio, select_tail_reference,
)


def test_ratio_preserves_gain_and_handles_zero_fields():
    for gain in (1., 1e-7, 1e-8, 1e-200):
        ratio = calc_internal_external_ratio(gain*np.array([1., .01]))
        np.testing.assert_allclose(ratio, 40., atol=.001)
        assert not select_tail_reference([3], [ratio])['fallback']
    assert calc_internal_external_ratio([1., 0.]) == np.inf
    assert calc_internal_external_ratio([0., 1.]) == -np.inf
    assert np.isnan(calc_internal_external_ratio([0., 0.]))
    assert mean_field_ratio([np.nan, 40.]) == 40.
    assert not select_tail_reference([3], [np.inf])['fallback']
