import duckdb
import pandas as pd
import pytest

from dagster_project.dagster_project.ml.data import (
    load_features,
    split_by_origin,
)


def feature_frame() -> pd.DataFrame:
    """Create a small feature fixture."""
    return pd.DataFrame(
        {
            "reference_year": [2020, 2021, 2022, 2023, 2024],
            "geography": ["Ottawa"] * 5,
            "structure_type": ["Apartment"] * 5,
            "unit_type": ["One bedroom"] * 5,
            "rent_growth_percent": [1, 2, 3, 4, 5],
            "target_rent_growth_next": [2, 3, 4, 5, None],
        }
    )


def test_split_by_origin_is_time_safe():
    train, test = split_by_origin(feature_frame(), origin_year=2023)

    assert train["reference_year"].tolist() == [2020, 2021, 2022]
    assert test["reference_year"].tolist() == [2023]
    assert (train["reference_year"] < 2023).all()
    assert (test["reference_year"] == 2023).all()


def test_split_excludes_rows_without_targets():
    train, test = split_by_origin(feature_frame(), origin_year=2024)

    assert train["reference_year"].tolist() == [2020, 2021, 2022, 2023]
    assert test.empty


def test_load_features_reads_duckdb_table(tmp_path):
    database_path = tmp_path / "features.duckdb"
    connection = duckdb.connect(str(database_path))
    try:
        connection.register("fixture", feature_frame())
        connection.execute(
            "create table mart_rent_features as select * from fixture"
        )
    finally:
        connection.close()

    loaded = load_features(database_path)

    assert len(loaded) == 5
    assert loaded["reference_year"].tolist() == [2020, 2021, 2022, 2023, 2024]


def test_load_features_rejects_missing_table(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        load_features(tmp_path / "missing.duckdb")
