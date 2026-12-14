from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


ENTITY_COLUMNS = [
    "geography",
    "structure_type",
    "unit_type",
]

TARGET_COLUMN = "target_rent_growth_next"
YEAR_COLUMN = "reference_year"


def load_features(
    database_path: str | Path,
    table_name: str = "mart_rent_features",
) -> pd.DataFrame:
    """Load the feature mart from DuckDB in read-only mode."""
    database_path = Path(database_path)

    try:
        connection = duckdb.connect(str(database_path), read_only=True)
    except duckdb.IOException as error:
        raise ValueError(
            f"DuckDB database does not exist: {database_path}"
        ) from error

    try:
        table_exists = connection.execute(
            """
            select count(*)
            from information_schema.tables
            where table_schema = 'main'
              and table_name = ?
            """,
            [table_name],
        ).fetchone()[0]

        if table_exists != 1:
            raise ValueError(f"Table main.{table_name} does not exist")

        dataframe = connection.execute(
            f'select * from main."{table_name}"'
        ).fetchdf()
    finally:
        connection.close()

    required_columns = {
        *ENTITY_COLUMNS,
        YEAR_COLUMN,
        TARGET_COLUMN,
    }

    missing_columns = sorted(required_columns - set(dataframe.columns))

    if missing_columns:
        raise ValueError(
            "Feature mart is missing columns: "
            + ", ".join(missing_columns)
        )

    return dataframe.sort_values(
        [*ENTITY_COLUMNS, YEAR_COLUMN]
    ).reset_index(drop=True)


def split_by_origin(
    features: pd.DataFrame,
    origin_year: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Create a leakage-safe train/test split for one historical origin.

    Training rows have feature years <= origin_year - 1.
    Test rows have feature year == origin_year.
    Rows without a target are excluded because this split is for evaluation.
    """
    if not isinstance(origin_year, int):
        raise TypeError("origin_year must be an integer")

    required_columns = {
        *ENTITY_COLUMNS,
        YEAR_COLUMN,
        TARGET_COLUMN,
    }
    missing_columns = sorted(required_columns - set(features.columns))

    if missing_columns:
        raise ValueError(
            "Features are missing columns: "
            + ", ".join(missing_columns)
        )

    train = features[
        (features[YEAR_COLUMN] <= origin_year - 1)
        & features[TARGET_COLUMN].notna()
    ].copy()

    test = features[
        (features[YEAR_COLUMN] == origin_year)
        & features[TARGET_COLUMN].notna()
    ].copy()

    sort_columns = [*ENTITY_COLUMNS, YEAR_COLUMN]

    return (
        train.sort_values(sort_columns).reset_index(drop=True),
        test.sort_values(sort_columns).reset_index(drop=True),
    )


def split_by_origin(
    features: pd.DataFrame,
    origin_year: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Create a leakage-safe train/test split for one historical origin.

    Training rows have feature years <= origin_year - 1.
    Test rows have feature year == origin_year.
    Rows without a target are excluded because this split is for evaluation.
    """
    if not isinstance(origin_year, int):
        raise TypeError("origin_year must be an integer")

    required_columns = {
        *ENTITY_COLUMNS,
        YEAR_COLUMN,
        TARGET_COLUMN,
    }
    missing_columns = sorted(required_columns - set(features.columns))

    if missing_columns:
        raise ValueError(
            "Features are missing columns: "
            + ", ".join(missing_columns)
        )

    train = features[
        (features[YEAR_COLUMN] <= origin_year - 1)
        & features[TARGET_COLUMN].notna()
    ].copy()

    test = features[
        (features[YEAR_COLUMN] == origin_year)
        & features[TARGET_COLUMN].notna()
    ].copy()

    sort_columns = [*ENTITY_COLUMNS, YEAR_COLUMN]

    return (
        train.sort_values(sort_columns).reset_index(drop=True),
        test.sort_values(sort_columns).reset_index(drop=True),
    )