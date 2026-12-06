# Ottawa Student Housing Affordability Tracker

An end-to-end data engineering project that combines Ottawa-area rental, inflation, and income data to analyze housing affordability.

The project is designed to demonstrate practical data engineering and analytics workflow skills:

- Python ingestion and transformation
- Dagster asset orchestration
- Pandera DataFrame validation
- Parquet data layers
- dbt SQL modeling
- DuckDB warehousing
- pytest and dbt testing
- Dockerized execution
- GitHub Actions CI

The detailed engineering walkthrough is available in
[`docs/ELT_development.md`](docs/ELT_development.md).

Project documentation is organized under [`docs/`](docs/), including the
[ML forecasting plan](docs/ml/PLAN_forecasting_mlops.md) and
[ML data audit](docs/ml/data_audit.md).

## Project question

How have Ottawa-area rents changed over time relative to inflation and median after-tax income?

The project produces a housing affordability mart with metrics such as:

- Monthly and annual rent
- Rent growth
- CPI growth
- CPI-adjusted rent
- Annual median after-tax income
- Rent burden percentage

The income measure is a general population measure, not a student-specific income measure. The project uses it as an affordability benchmark and documents this limitation.

## Architecture

```text
Bank of Canada CPI API ─────┐
CMHC rental data ───────────┼──> Dagster ──> raw ──> Pandera ──> bronze Parquet
Statistics Canada income ──┘

bronze Parquet ──> dbt staging ──> dbt intermediate ──> dbt mart ──> DuckDB
                                                                    │
                                                                    └──> Power BI
```

This is a hybrid ETL/ELT design:

- Dagster extracts source data and creates validated bronze Parquet files.
- dbt performs warehouse transformations inside DuckDB.
- The final analytical model is exposed through the DuckDB mart for reporting.

## Data sources

### Bank of Canada CPI

- Source: Bank of Canada Valet API
- Series: `V41690973`
- Frequency: monthly
- Raw file: `data/raw/bank_of_canada/cpi/bank_of_canada_cpi.json`

### CMHC rental data

- Source: CMHC rental market data
- Table: Statistics Canada table `34100133`
- Geography: Ottawa-Gatineau, Ontario part
- Raw file: `data/raw/cmhc/rental_market/34100133-eng.zip`

### Statistics Canada income

- Source: Statistics Canada table `11100238`
- Geography: Ottawa-Gatineau, Ontario/Quebec
- Measure: median after-tax income
- Unit: 2024 constant dollars
- Raw file: `data/raw/statcan/income/11100238-eng.zip`

The StatCan downloads may return HTTP 403 responses from some Docker or CI network environments. The ingestion clients support cached official ZIP files in the paths above. This allows the transformation pipeline to continue using a known source snapshot when live downloads are unavailable.

## Repository structure

```text
ottawa-housing-de/
├── README.md
├── docs/
│   ├── README.md
│   ├── ELT_development.md
│   └── ml/
│       ├── PLAN_forecasting_mlops.md
│       └── data_audit.md
├── powerbi/
│   └── Dashboard.pbix
├── ml/
│   └── config.yaml
├── scripts/
│   └── ml_data_audit.py
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .github/
│   └── workflows/
│       └── ci.yml
├── dagster_project/
│   ├── requirements.txt
│   └── dagster_project/
│       ├── assets/
│       ├── ingestion/
│       └── definitions.py
├── dbt_project/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── models/
│   │   ├── staging/
│   │   ├── intermediate/
│   │   └── marts/
│   └── tests/
├── data/
│   ├── raw/
│   ├── bronze/
│   └── warehouse/
└── tests/
```

## Output layers

### Raw

Raw source responses and downloaded ZIP files are stored under:

```text
data/raw/
```

### Bronze

Dagster and Pandera create validated Parquet files under:

```text
data/bronze/
```

The bronze outputs are:

```text
data/bronze/bank_of_canada/cpi/cpi.parquet
data/bronze/cmhc/rental_market/rents.parquet
data/bronze/statcan/income/income.parquet
```

### Warehouse

dbt builds the DuckDB warehouse:

```text
data/warehouse/ottawa_housing.duckdb
```

The database contains:

```text
stg_cpi
stg_cmhc_rents
stg_income
int_annual_cpi
mart_housing_affordability
```

The primary reporting relation is:

```text
mart_housing_affordability
```

## Main dbt models

### Staging

The staging models read bronze Parquet files and apply consistent SQL data types:

```text
dbt_project/models/staging/stg_cpi.sql
dbt_project/models/staging/stg_cmhc_rents.sql
dbt_project/models/staging/stg_income.sql
```

### Intermediate

`int_annual_cpi.sql` aggregates monthly CPI observations into annual average CPI.

### Mart

`mart_housing_affordability.sql` joins annual rent, annual CPI, and annual income by year.

The mart includes:

```text
reference_year
geography
structure_type
unit_type
rent_value
annual_average_cpi
income_geography
annual_median_after_tax_income
annual_rent
rent_growth_percent
cpi_growth_percent
rent_in_2002_cpi_dollars
rent_burden_percent
```

## Important limitations

### Geography mismatch

CMHC rent data uses:

```text
Ottawa-Gatineau, Ontario part
```

Income data uses:

```text
Ottawa-Gatineau, Ontario/Quebec
```

Because the labels do not match exactly, the mart joins rent and income by year while preserving both geography fields. This is an approximation and should be disclosed when interpreting the results.

### Income interpretation

The income data represents median after-tax income for the selected geography. It is not student-specific, so `rent_burden_percent` should not be interpreted as the exact rent burden of a typical student.

### Live-source availability

External source services can impose rate limits or block requests from Docker and CI networks. Cached official raw files can be used for reproducible local transformations. A future improvement would be to separate live ingestion tests from fixture-based CI tests.

## Local setup

### Requirements

You can run the project locally with Python and the dependencies in:

```text
dagster_project/requirements.txt
```

The project dependencies include:

- Dagster
- pandas
- Pandera
- PyArrow
- requests
- pytest
- dbt-duckdb

### Run Python tests

From the project root:

```powershell
pytest
```

### Run dbt locally

```powershell
dbt build --project-dir dbt_project --profiles-dir dbt_project --no-partial-parse
```

The dbt profile writes to:

```text
data/warehouse/ottawa_housing.duckdb
```

## Docker usage

Docker provides a consistent Python, Dagster, dbt, and DuckDB environment.

Build the image:

```powershell
docker compose build
```

Run the Dagster ingestion assets:

```powershell
docker compose run --rm dagster
```

Run Python tests:

```powershell
docker compose run --rm dbt pytest
```

Run dbt models and tests:

```powershell
docker compose run --rm dbt
```

The recommended execution order is:

```text
Dagster ingestion
        ↓
bronze Parquet files
        ↓
dbt build
        ↓
DuckDB mart
```

The local `data/` directory is mounted into the containers, so generated Parquet files and the DuckDB database persist after the temporary containers are removed.

## Testing strategy

### Python and Pandera

Python tests in `tests/` cover bronze transformation behavior, Parquet output, expected columns, and invalid-data handling.

Pandera validates source DataFrames before they are written to the bronze layer.

### dbt tests

Schema tests are defined in:

```text
dbt_project/models/schema.yml
```

Singular SQL tests are located in:

```text
dbt_project/tests/
```

They check required values, accepted source values, positive metrics, and uniqueness of the mart grain.

## GitHub Actions

The CI workflow is:

```text
.github/workflows/ci.yml
```

It runs on pushes and pull requests targeting `main`, and can also be started manually.

CI performs the following steps:

1. Checks out the repository.
2. Builds the Docker image.
3. Runs Dagster ingestion.
4. Runs pytest.
5. Runs dbt models and tests.

This verifies that the pipeline works in a clean Linux container rather than only in the local development environment.

## Power BI dashboard

The Power BI dashboard uses the final analytical mart:

```text
mart_housing_affordability
```

It is stored in:

```text
data/warehouse/ottawa_housing.duckdb
```

The dashboard includes:

- Overview KPIs
- Rent trends by year, unit type, and structure type
- Rent growth compared with CPI growth
- Rent burden over time
- Inflation-adjusted rent comparisons
- Methodology and data limitations

The Power BI report file is available here:

[Download the Ottawa Housing Power BI dashboard](powerbi/Dashboard.pbix)

The report connects to DuckDB through the `Ottawa Housing` ODBC data source. To open it on another machine, configure an ODBC DSN that points to the local warehouse path, or export `mart_housing_affordability` to Parquet or CSV and update the report's data source.

The income measure is an area-level median after-tax income benchmark, not student-specific income. The dashboard should therefore be interpreted as a general housing affordability analysis rather than an exact measure of student affordability.

## Project status

Completed:

- Source ingestion clients
- Dagster asset orchestration
- Pandera bronze validation
- Bronze Parquet outputs
- dbt staging and intermediate models
- Housing affordability mart
- Python and dbt tests
- Docker execution
- GitHub Actions CI

Next:

- Add dashboard screenshots and final presentation polish
- Consider forecasting or machine learning after the analytical foundation is complete
