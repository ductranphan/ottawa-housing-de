import pandas as pd

from dagster_project.dagster_project.ml.backtest import backtest
from dagster_project.dagster_project.ml.baselines import NaiveBaseline


def panel() -> pd.DataFrame:
    rows = []
    for entity in ["A", "B"]:
        for year in range(2000, 2008):
            growth = float(year - 1999)
            rows.append(
                {
                    "reference_year": year,
                    "geography": "Ottawa",
                    "structure_type": "Apartment",
                    "unit_type": entity,
                    "rent_growth_percent": growth,
                    "target_rent_growth_next": (
                        growth + 1 if year < 2007 else None
                    ),
                }
            )
    return pd.DataFrame(rows)


def test_backtest_builds_expanding_folds():
    predictions, summary = backtest(
        panel(),
        {"naive": NaiveBaseline},
        min_train_years=3,
    )

    assert predictions["fold_year"].nunique() == 4
    assert predictions["fold_year"].tolist()[:2] == [2003, 2003]
    assert summary.loc[0, "model"] == "naive"
    assert summary.loc[0, "n_folds"] == 4


def test_backtest_predictions_contain_errors():
    predictions, _ = backtest(
        panel(),
        {"naive": NaiveBaseline},
        min_train_years=3,
    )

    assert {"y_true", "y_pred", "error", "model"} <= set(
        predictions.columns
    )
    assert (predictions["error"] == 1.0).all()
