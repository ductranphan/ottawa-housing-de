import numpy as np
import pandas as pd

from dagster_project.dagster_project.ml.models import (
    ElasticNetModel,
    EtsModel,
    GradientBoostingModel,
    RidgeModel,
)


def model_frame() -> pd.DataFrame:
    rows = []
    for year in range(2010, 2018):
        rows.append(
            {
                "reference_year": year,
                "geography": "Ottawa",
                "structure_type": "Apartment",
                "unit_type": "One bedroom",
                "rent_value": 1_000 + (year - 2010) * 20,
                "rent_growth_percent": float(year - 2009),
                "cpi_growth_percent": 2.0,
                "annual_median_after_tax_income": 50_000,
                "income_growth_percent": 2.0,
                "rent_burden_percent": 25.0,
                "rent_growth_lag1": float(year - 2010),
                "rent_growth_lag2": float(year - 2011),
                "cpi_growth_lag1": 2.0,
                "income_growth_lag1": 2.0,
                "rent_burden_lag1": 25.0,
                "rent_growth_roll3_mean": float(year - 2009),
                "rent_vs_cpi_gap": float(year - 2011),
                "target_rent_growth_next": float(year - 2008),
            }
        )
    return pd.DataFrame(rows)


def test_tabular_models_fit_and_predict():
    frame = model_frame()
    train = frame.iloc[:-2]
    test = frame.iloc[-2:]

    for model in [
        RidgeModel(),
        ElasticNetModel(),
        GradientBoostingModel(),
    ]:
        predictions = model.fit(train).predict(test)
        assert predictions.shape == (2,)
        assert np.isfinite(predictions).all()


def test_ets_model_fit_and_predict():
    frame = model_frame()
    model = EtsModel().fit(frame.iloc[:-2])
    predictions = model.predict(frame.iloc[-2:])

    assert predictions.shape == (2,)
    assert np.isfinite(predictions).all()
