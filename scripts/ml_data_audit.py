from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import yaml


ENTITY_COLUMNS = ["geography", "structure_type", "unit_type"]
MART_COLUMNS = [
    "reference_year",
    *ENTITY_COLUMNS,
    "rent_growth_percent",
    "cpi_growth_percent",
    "annual_median_after_tax_income",
]


def load_min_train_years(config_path: Path) -> int:
    """Load the minimum training-year setting from the ML configuration."""
    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}

    value = config.get("min_train_years", 5)

    if not isinstance(value, int) or value < 1:
        raise ValueError("min_train_years must be a positive integer")

    return value


def quote_identifier(identifier: str) -> str:
    """Safely quote a DuckDB identifier."""
    return '"' + identifier.replace('"', '""') + '"'


def validate_mart_columns(connection: duckdb.DuckDBPyConnection, table: str) -> None:
    """Ensure the expected mart and columns exist."""
    table_exists = connection.execute(
        """
        select count(*)
        from information_schema.tables
        where table_schema = 'main'
          and table_name = ?
        """,
        [table],
    ).fetchone()[0]

    if table_exists != 1:
        raise RuntimeError(f"Table main.{table} does not exist")

    columns = {
        row[0]
        for row in connection.execute(
            """
            select column_name
            from information_schema.columns
            where table_schema = 'main'
              and table_name = ?
            """,
            [table],
        ).fetchall()
    }

    missing = sorted(set(MART_COLUMNS) - columns)

    if missing:
        raise RuntimeError(
            f"Table main.{table} is missing columns: {', '.join(missing)}"
        )


def audit_mart(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    min_train_years: int,
) -> None:
    """Print row, coverage, null, and backtest-fold audit results."""
    table_sql = quote_identifier(table)
    entity_sql = ", ".join(quote_identifier(column) for column in ENTITY_COLUMNS)
    entity_group_sql = ", ".join(
        f"feature_rows.{quote_identifier(column)}"
        for column in ENTITY_COLUMNS
    )

    connection.execute(
        f"""
        create or replace temporary view feature_rows as
        select
            reference_year,
            {entity_sql},
            rent_growth_percent,
            cpi_growth_percent,
            annual_median_after_tax_income,

            lag(reference_year) over (
                partition by {entity_sql}
                order by reference_year
            ) as previous_year,

            lag(reference_year, 2) over (
                partition by {entity_sql}
                order by reference_year
            ) as two_years_ago,

            lead(reference_year) over (
                partition by {entity_sql}
                order by reference_year
            ) as next_year,

            lead(rent_growth_percent) over (
                partition by {entity_sql}
                order by reference_year
            ) as target_rent_growth
        from main.{table_sql}
        """
    )

    total_rows = connection.execute(
        "select count(*) from feature_rows"
    ).fetchone()[0]

    min_year, max_year = connection.execute(
        """
        select min(reference_year), max(reference_year)
        from feature_rows
        """
    ).fetchone()

    entity_count = connection.execute(
        f"""
        select count(*)
        from (
            select distinct {entity_sql}
            from feature_rows
        )
        """
    ).fetchone()[0]

    print("ML data audit")
    print("=============")
    print(f"Mart: main.{table}")
    print(f"Rows: {total_rows}")
    print(f"Entities: {entity_count}")
    print(f"Year range: {min_year}–{max_year}")
    print(f"Configured minimum training years: {min_train_years}")

    print("\nNull counts")
    print("-----------")

    null_counts = connection.execute(
        """
        select
            count(*) filter (where rent_growth_percent is null),
            count(*) filter (where cpi_growth_percent is null),
            count(*) filter (
                where annual_median_after_tax_income is null
            )
        from feature_rows
        """
    ).fetchone()

    print(f"rent_growth_percent: {null_counts[0]}")
    print(f"cpi_growth_percent: {null_counts[1]}")
    print(f"annual_median_after_tax_income: {null_counts[2]}")

    print("\nEntity coverage")
    print("---------------")

    entity_rows = connection.execute(
        f"""
        select
            {entity_group_sql},
            count(*) as row_count,
            min(feature_rows.reference_year) as min_year,
            max(feature_rows.reference_year) as max_year,
            count(*) filter (
                where feature_rows.rent_growth_percent is null
            ) as null_rent_growth,
            count(*) filter (
                where feature_rows.cpi_growth_percent is null
            ) as null_cpi_growth,
            count(*) filter (
                where feature_rows.annual_median_after_tax_income is null
            ) as null_income,
            count(*) filter (
                where feature_rows.next_year = feature_rows.reference_year + 1
                  and feature_rows.target_rent_growth is not null
            ) as valid_targets,
            count(*) filter (
                where feature_rows.next_year is not null
                  and feature_rows.next_year <> feature_rows.reference_year + 1
            ) as year_gap_rows
        from feature_rows
        group by {entity_group_sql}
        order by {entity_group_sql}
        """
    ).fetchall()

    headers = [
        *ENTITY_COLUMNS,
        "rows",
        "min_year",
        "max_year",
        "null_rent_growth",
        "null_cpi_growth",
        "null_income",
        "valid_targets",
        "year_gap_rows",
    ]

    print(" | ".join(headers))
    for row in entity_rows:
        print(" | ".join(str(value) for value in row))

    print("\nMissing years")
    print("-------------")

    entities = connection.execute(
        f"""
        select distinct {entity_sql}
        from feature_rows
        order by {entity_sql}
        """
    ).fetchall()

    for entity in entities:
        years = [
            row[0]
            for row in connection.execute(
                f"""
                select reference_year
                from feature_rows
                where {" and ".join(
                    f"{quote_identifier(column)} = ?"
                    for column in ENTITY_COLUMNS
                )}
                order by reference_year
                """,
                list(entity),
            ).fetchall()
        ]

        if not years:
            continue

        missing_years = [
            year
            for year in range(years[0], years[-1] + 1)
            if year not in years
        ]

        entity_label = ", ".join(
            f"{column}={value}"
            for column, value in zip(ENTITY_COLUMNS, entity)
        )

        if missing_years:
            print(f"{entity_label}: {missing_years}")
        else:
            print(f"{entity_label}: none")

    usable_training_rows = connection.execute(
        """
        select count(*)
        from feature_rows
        where previous_year = reference_year - 1
          and two_years_ago = reference_year - 2
          and next_year = reference_year + 1
          and rent_growth_percent is not null
          and target_rent_growth is not null
        """
    ).fetchone()[0]

    print("\nUsable training rows")
    print("--------------------")
    print(
        "Rows with two consecutive historical lags and "
        f"a consecutive next-year target: {usable_training_rows}"
    )

    fold_rows = connection.execute(
        """
        with valid_test_rows as (
            select distinct reference_year as origin_year
            from feature_rows
            where next_year = reference_year + 1
              and target_rent_growth is not null
        ),
        training_years as (
            select
                test.origin_year,
                count(distinct train.reference_year) as train_year_count
            from valid_test_rows as test
            join feature_rows as train
              on train.reference_year <= test.origin_year - 1
             and train.rent_growth_percent is not null
             and train.target_rent_growth is not null
            group by test.origin_year
        )
        select origin_year, train_year_count
        from training_years
        where train_year_count >= ?
        order by origin_year
        """,
        [min_train_years],
    ).fetchall()

    print("\nPotential backtest folds")
    print("------------------------")
    print(f"Number of folds: {len(fold_rows)}")

    if fold_rows:
        print(
            "Origin years: "
            + ", ".join(str(origin_year) for origin_year, _ in fold_rows)
        )
    else:
        print("No folds satisfy the configured minimum training history.")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Audit the housing affordability mart for ML forecasting."
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ottawa_housing.duckdb"),
        help="Path to the DuckDB database.",
    )
    parser.add_argument(
        "--table",
        default="mart_housing_affordability",
        help="Mart table to audit.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("ml/config.yaml"),
        help="Path to the ML configuration file.",
    )
    return parser.parse_args()


def main() -> None:
    """Run the read-only mart audit."""
    args = parse_args()
    min_train_years = load_min_train_years(args.config)

    connection = duckdb.connect(str(args.database), read_only=True)

    try:
        validate_mart_columns(connection, args.table)
        audit_mart(connection, args.table, min_train_years)
    finally:
        connection.close()


if __name__ == "__main__":
    main()