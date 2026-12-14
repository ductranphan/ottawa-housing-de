"""Candidate forecasting models with a shared fit/predict interface."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .baselines import ENTITY_COLUMNS, NaiveBaseline, TARGET_COLUMN


NUMERIC_FEATURES = [
    "reference_year",
    "rent_value",
    "rent_growth_percent",
    "cpi_growth_percent",
    "annual_median_after_tax_income",
    "income_growth_percent",
    "rent_burden_percent",
    "rent_growth_lag1",
    "rent_growth_lag2",
    "cpi_growth_lag1",
    "income_growth_lag1",
    "rent_burden_lag1",
    "rent_growth_roll3_mean",
    "rent_vs_cpi_gap",
]


def _feature_columns(dataframe: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Return available categorical and numeric model features."""
    categorical = [column for column in ENTITY_COLUMNS if column in dataframe]
    numeric = [
        column
        for column in NUMERIC_FEATURES
        if column in dataframe and column != TARGET_COLUMN
    ]
    if not categorical and not numeric:
        raise ValueError("No usable model features were found")
    return categorical, numeric


def _make_preprocessor(
    categorical: list[str],
    numeric: list[str],
) -> ColumnTransformer:
    """Build deterministic preprocessing for tabular candidates."""
    categorical_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "one_hot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
            ),
        ]
    )
    numeric_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]
    )
    return ColumnTransformer(
        [
            ("categorical", categorical_pipeline, categorical),
            ("numeric", numeric_pipeline, numeric),
        ],
        remainder="drop",
    )


class TabularModel:
    """Base class for sklearn tabular candidates."""

    estimator_factory: Callable[[], object]

    def __init__(self) -> None:
        self.pipeline: Pipeline | None = None
        self.feature_columns: list[str] | None = None

    def fit(self, train_df: pd.DataFrame) -> "TabularModel":
        """Fit preprocessing and the estimator on training rows."""
        train_df = train_df.dropna(subset=[TARGET_COLUMN])
        categorical, numeric = _feature_columns(train_df)
        self.feature_columns = [*categorical, *numeric]
        preprocessor = _make_preprocessor(categorical, numeric)
        self.pipeline = Pipeline(
            [
                ("preprocessor", preprocessor),
                ("estimator", self.estimator_factory()),
            ]
        )
        self.pipeline.fit(
            train_df[self.feature_columns],
            train_df[TARGET_COLUMN],
        )
        return self

    def predict(self, test_df: pd.DataFrame) -> np.ndarray:
        """Predict from rows with the same feature schema."""
        if self.pipeline is None or self.feature_columns is None:
            raise RuntimeError("Call fit before predict")
        return np.asarray(
            self.pipeline.predict(test_df[self.feature_columns]),
            dtype=float,
        )


class RidgeModel(TabularModel):
    """Ridge regression with imputation, scaling, and one-hot encoding."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.estimator_factory = lambda: Ridge(alpha=self.alpha)
        super().__init__()


class ElasticNetModel(TabularModel):
    """Elastic Net regression with deterministic regularization."""

    def __init__(
        self,
        alpha: float = 0.1,
        l1_ratio: float = 0.5,
    ) -> None:
        self.alpha = alpha
        self.l1_ratio = l1_ratio
        self.estimator_factory = lambda: ElasticNet(
            alpha=self.alpha,
            l1_ratio=self.l1_ratio,
            max_iter=10_000,
            random_state=42,
        )
        super().__init__()


class GradientBoostingModel(TabularModel):
    """Shallow gradient boosting regressor for nonlinear relationships."""

    def __init__(
        self,
        n_estimators: int = 50,
        learning_rate: float = 0.05,
        max_depth: int = 2,
        random_state: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.max_depth = max_depth
        self.random_state = random_state
        self.estimator_factory = lambda: GradientBoostingRegressor(
            n_estimators=self.n_estimators,
            learning_rate=self.learning_rate,
            max_depth=self.max_depth,
            random_state=self.random_state,
        )
        super().__init__()


class EtsModel:
    """Per-entity Holt exponential smoothing with naive fallbacks."""

    def __init__(self) -> None:
        self.models: dict[tuple[object, ...], object] = {}
        self.fallback_keys: set[tuple[object, ...]] = set()
        self.fallback_count = 0
        self.naive = NaiveBaseline()

    def fit(self, train_df: pd.DataFrame) -> "EtsModel":
        """Fit one damped-trend ETS model for each entity."""
        required = {*ENTITY_COLUMNS, "rent_growth_percent"}
        missing = sorted(required - set(train_df.columns))
        if missing:
            raise ValueError(
                "train_df is missing columns: " + ", ".join(missing)
            )

        self.models = {}
        self.fallback_keys = set()
        self.fallback_count = 0
        self.naive.fit(train_df)

        for key_values, entity_df in train_df.groupby(
            ENTITY_COLUMNS,
            dropna=False,
        ):
            key = tuple(key_values) if isinstance(key_values, tuple) else (key_values,)
            series = (
                entity_df.sort_values("reference_year")["rent_growth_percent"]
                .dropna()
                .astype(float)
            )
            try:
                if len(series) < 3:
                    raise ValueError("ETS requires at least three observations")
                self.models[key] = ExponentialSmoothing(
                    series.to_numpy(),
                    trend="add",
                    damped_trend=True,
                    initialization_method="estimated",
                ).fit(optimized=True)
            except Exception:
                self.fallback_keys.add(key)
                self.fallback_count += 1
        return self

    def predict(self, test_df: pd.DataFrame) -> np.ndarray:
        """Predict one step per entity, falling back to the naive baseline."""
        if not self.models and not self.fallback_keys:
            raise RuntimeError("Call fit before predict")

        predictions = []
        naive_predictions = self.naive.predict(test_df)

        for index, (_, row) in enumerate(test_df.iterrows()):
            key = tuple(row[column] for column in ENTITY_COLUMNS)
            model = self.models.get(key)
            if model is None:
                predictions.append(naive_predictions[index])
                continue
            try:
                predictions.append(float(model.forecast(1)[0]))
            except Exception:
                predictions.append(naive_predictions[index])
                self.fallback_count += 1
        return np.asarray(predictions, dtype=float)
