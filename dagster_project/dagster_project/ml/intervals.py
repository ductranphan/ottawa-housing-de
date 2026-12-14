"""Empirical prediction intervals from historical backtest residuals."""

from __future__ import annotations

import numpy as np


def residual_quantile_offsets(
    residuals: np.ndarray,
    quantiles: tuple[float, float] = (0.1, 0.9),
) -> tuple[float, float]:
    """
    Calculate lower and upper residual offsets.

    Residuals must be defined as ``actual - prediction``. Therefore the
    offsets are added to a future point prediction.
    """
    if len(quantiles) != 2:
        raise ValueError("quantiles must contain exactly two values")
    lower, upper = quantiles
    if not 0 <= lower < upper <= 1:
        raise ValueError("quantiles must satisfy 0 <= lower < upper <= 1")

    values = np.asarray(residuals, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        raise ValueError("At least one finite residual is required")

    offsets = np.quantile(values, [lower, upper])
    return float(offsets[0]), float(offsets[1])


def prediction_interval(
    point_forecast: float | np.ndarray,
    offsets: tuple[float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Apply empirical residual offsets to point forecasts."""
    lower_offset, upper_offset = offsets
    point = np.asarray(point_forecast, dtype=float)
    return point + lower_offset, point + upper_offset


def empirical_coverage(
    actual: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
) -> float:
    """Return the share of actuals contained by prediction intervals."""
    actual_values = np.asarray(actual, dtype=float)
    lower_values = np.asarray(lower, dtype=float)
    upper_values = np.asarray(upper, dtype=float)

    if not (
        actual_values.shape
        == lower_values.shape
        == upper_values.shape
    ):
        raise ValueError("actual, lower, and upper must have equal shapes")
    if np.any(lower_values > upper_values):
        raise ValueError("lower interval values cannot exceed upper values")
    return float(
        np.mean(
            (actual_values >= lower_values)
            & (actual_values <= upper_values)
        )
    )
