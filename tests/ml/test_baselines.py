import numpy as np
import pandas as pd
import pytest

from dagster_project.dagster_project.ml.baselines import (
    CpiPassThroughBaseline,
    ExpandingMeanBaseline,
    NaiveBaseline,
)


def training_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "geography": ["Ottawa", "Ottawa"],
            "structure_type": ["Apartment", "Apartment"],
            "unit_type": ["One bedroom", "One bedroom"],
            "rent_growth_percent": [2.0, 4.0],
            "cpi_growth_percent": [1.0, 3.0],
            "target_rent_growth_next": [4.0, 6.0],
        }
    )


def test_naive_baseline_uses_current_rent_growth():
    model = NaiveBaseline().fit(training_frame())
    predictions = model.predict(training_frame())
    np.testing.assert_allclose(predictions, [2.0, 4.0])


def test_cpi_baseline_uses_current_cpi_growth():
    model = CpiPassThroughBaseline().fit(training_frame())
    predictions = model.predict(training_frame())
    np.testing.assert_allclose(predictions, [1.0, 3.0])


def test_expanding_mean_uses_entity_history_and_global_fallback():
    train = training_frame()
    model = ExpandingMeanBaseline().fit(train)
    test = pd.DataFrame(
        {
            "geography": ["Ottawa", "Other"],
            "structure_type": ["Apartment", "Apartment"],
            "unit_type": ["One bedroom", "One bedroom"],
        }
    )

    predictions = model.predict(test)

    np.testing.assert_allclose(predictions, [5.0, 5.0])


def test_expanding_mean_requires_fit():
    with pytest.raises(RuntimeError, match="Call fit"):
        ExpandingMeanBaseline().predict(training_frame())
