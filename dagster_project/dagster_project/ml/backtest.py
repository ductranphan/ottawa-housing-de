"""Expanding-window backtesting and evaluation metrics."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from .baselines import TARGET_COLUMN
from .data import split_by_origin


ModelFactory = Callable[[], object]


def mean_absolute_error(y_true: pd.Series, y_pred: np.ndarray) -> float:
    """Calculate mean absolute error in percentage points."""
    return float(np.mean(np.abs(y_true.to_numpy() - y_pred)))


def root_mean_squared_error(
    y_true: pd.Series,
    y_pred: np.ndarray,
) -> float:
    """Calculate root mean squared error in percentage points."""
    return float(np.sqrt(np.mean((y_true.to_numpy() - y_pred) ** 2)))


def mase(
    model_mae: float,
    naive_mae: float,
) -> float:
    """Calculate model MAE relative to naive MAE."""
    if naive_mae == 0:
        return float("nan")
    return float(model_mae / naive_mae)


def _origin_years(
    features: pd.DataFrame,
    min_train_years: int,
) -> list[int]:
    """Find origins with enough historical years and an evaluable test set."""
    years = sorted(features["reference_year"].dropna().unique())
    origins = []

    for origin in years:
        train, test = split_by_origin(features, int(origin))
        if (
            train["reference_year"].nunique() >= min_train_years
            and not test.empty
        ):
            origins.append(int(origin))

    return origins


def backtest(
    features: pd.DataFrame,
    model_factories: dict[str, ModelFactory],
    min_train_years: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Run an expanding-window backtest for every supplied model.

    Returns row-level predictions and a model-level leaderboard.
    """
    if min_train_years < 1:
        raise ValueError("min_train_years must be positive")
    if not model_factories:
        raise ValueError("At least one model factory is required")

    prediction_rows: list[dict[str, object]] = []
    fold_rows: list[dict[str, object]] = []

    for origin_year in _origin_years(features, min_train_years):
        train, test = split_by_origin(features, origin_year)

        for model_name, factory in model_factories.items():
            model = factory()
            model.fit(train)
            predictions = np.asarray(model.predict(test), dtype=float)

            if len(predictions) != len(test):
                raise ValueError(
                    f"{model_name} returned {len(predictions)} predictions "
                    f"for {len(test)} test rows"
                )

            for row, prediction in zip(
                test.to_dict("records"),
                predictions,
                strict=True,
            ):
                actual = float(row[TARGET_COLUMN])
                prediction_rows.append(
                    {
                        "fold_year": origin_year,
                        "geography": row["geography"],
                        "structure_type": row["structure_type"],
                        "unit_type": row["unit_type"],
                        "y_true": actual,
                        "y_pred": float(prediction),
                        "error": actual - float(prediction),
                        "model": model_name,
                    }
                )

            fold_rows.append(
                {
                    "fold_year": origin_year,
                    "model": model_name,
                    "mae": mean_absolute_error(
                        test[TARGET_COLUMN],
                        predictions,
                    ),
                    "n_fallbacks": int(
                        getattr(model, "fallback_count", 0)
                    ),
                }
            )

    predictions_df = pd.DataFrame(prediction_rows)
    folds_df = pd.DataFrame(fold_rows)

    if predictions_df.empty:
        raise ValueError("No valid backtest folds were generated")

    naive_mae = float(
        predictions_df.loc[
            predictions_df["model"] == "naive",
            "error",
        ].abs().mean()
    )

    summary_rows = []
    for model_name, model_predictions in predictions_df.groupby("model"):
        y_true = model_predictions["y_true"].to_numpy(dtype=float)
        y_pred = model_predictions["y_pred"].to_numpy(dtype=float)
        model_mae = float(np.mean(np.abs(y_true - y_pred)))
        model_rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
        model_folds = folds_df[folds_df["model"] == model_name]

        summary_rows.append(
            {
                "model": model_name,
                "mae": model_mae,
                "rmse": model_rmse,
                "mase": mase(model_mae, naive_mae),
                "mean_fold_mae": float(model_folds["mae"].mean()),
                "n_folds": int(model_folds["fold_year"].nunique()),
                "n_fallbacks": int(model_folds["n_fallbacks"].sum()),
            }
        )

    return predictions_df, pd.DataFrame(summary_rows).sort_values(
        "mae"
    ).reset_index(drop=True)


def default_model_factories() -> dict[str, ModelFactory]:
    """Return the Phase 2 baseline and candidate model factories."""
    from .baselines import (
        CpiPassThroughBaseline,
        ExpandingMeanBaseline,
        NaiveBaseline,
    )
    from .models import (
        ElasticNetModel,
        EtsModel,
        GradientBoostingModel,
        RidgeModel,
    )

    return {
        "naive": NaiveBaseline,
        "expanding_mean": ExpandingMeanBaseline,
        "cpi_pass_through": CpiPassThroughBaseline,
        "ridge": RidgeModel,
        "elastic_net": ElasticNetModel,
        "gradient_boosting": GradientBoostingModel,
        "ets": EtsModel,
    }
