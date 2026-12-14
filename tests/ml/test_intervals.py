import numpy as np
import pytest

from dagster_project.dagster_project.ml.intervals import (
    empirical_coverage,
    prediction_interval,
    residual_quantile_offsets,
)


def test_residual_quantiles_and_prediction_interval():
    offsets = residual_quantile_offsets(
        np.array([-2.0, -1.0, 0.0, 1.0, 2.0])
    )
    lower, upper = prediction_interval(np.array([10.0]), offsets)

    assert lower[0] < 10.0 < upper[0]


def test_empirical_coverage():
    coverage = empirical_coverage(
        actual=np.array([0.0, 1.0, 3.0]),
        lower=np.array([-1.0, 0.0, 1.0]),
        upper=np.array([1.0, 2.0, 2.0]),
    )

    assert coverage == pytest.approx(2 / 3)


def test_invalid_quantiles_are_rejected():
    with pytest.raises(ValueError):
        residual_quantile_offsets(np.array([1.0]), (0.9, 0.1))
