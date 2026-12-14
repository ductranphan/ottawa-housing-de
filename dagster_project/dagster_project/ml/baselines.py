"""Simple forecasting baselines for annual rent-growth prediction."""

from __future__ import annotations

import numpy as np
import pandas as pd


ENTITY_COLUMNS = ["geography", "structure_type", "unit_type"]
TARGET_COLUMN = "target_rent_growth_next"


class NaiveBaseline:
    """Predict next-year rent growth using current-year rent growth."""

    def fit(self, train_df: pd.DataFrame) -> "NaiveBaseline":
        """Validate the training columns and return this fitted baseline."""
        if "rent_growth_percent" not in train_df:
            raise ValueError("train_df must contain rent_growth_percent")
        return self

    def predict(self, test_df: pd.DataFrame) -> np.ndarray:
        """Return current rent growth as the prediction."""
        values = test_df["rent_growth_percent"]
        if values.isna().any():
            raise ValueError("rent_growth_percent contains null values")
        return values.to_numpy(dtype=float)


class ExpandingMeanBaseline:
    """Predict each entity's historical mean target with a global fallback."""

    def __init__(self) -> None:
        self.entity_means: pd.Series | None = None
        self.global_mean: float | None = None

    def fit(self, train_df: pd.DataFrame) -> "ExpandingMeanBaseline":
        """Calculate entity-level means from the training targets."""
        required = {*ENTITY_COLUMNS, TARGET_COLUMN}
        missing = sorted(required - set(train_df.columns))
        if missing:
            raise ValueError(
                "train_df is missing columns: " + ", ".join(missing)
            )

        usable = train_df.dropna(subset=[TARGET_COLUMN])
        if usable.empty:
            raise ValueError("train_df contains no usable targets")

        self.entity_means = usable.groupby(ENTITY_COLUMNS)[TARGET_COLUMN].mean()
        self.global_mean = float(usable[TARGET_COLUMN].mean())
        return self

    def predict(self, test_df: pd.DataFrame) -> np.ndarray:
        """Return entity means, falling back to the global mean."""
        if self.entity_means is None or self.global_mean is None:
            raise RuntimeError("Call fit before predict")

        predictions = []
        for _, row in test_df.iterrows():
            key = tuple(row[column] for column in ENTITY_COLUMNS)
            try:
                prediction = self.entity_means.loc[key]
            except KeyError:
                prediction = self.global_mean
            predictions.append(float(prediction))
        return np.asarray(predictions, dtype=float)


class CpiPassThroughBaseline:
    """Predict next-year rent growth using current CPI growth."""

    def fit(self, train_df: pd.DataFrame) -> "CpiPassThroughBaseline":
        """Validate the training columns and return this fitted baseline."""
        if "cpi_growth_percent" not in train_df:
            raise ValueError("train_df must contain cpi_growth_percent")
        return self

    def predict(self, test_df: pd.DataFrame) -> np.ndarray:
        """Return current CPI growth as the prediction."""
        values = test_df["cpi_growth_percent"]
        if values.isna().any():
            raise ValueError("cpi_growth_percent contains null values")
        return values.to_numpy(dtype=float)
