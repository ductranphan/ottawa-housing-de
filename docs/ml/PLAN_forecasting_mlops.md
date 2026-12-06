# Implementation Plan: Forecasting MLOps Layer
Project: Ottawa Housing Affordability Tracker

> How to use with Cursor: put this file in the repo (e.g. `docs/ml/PLAN_forecasting_mlops.md`), open it in Cursor, and start with the kickoff prompt below. Work **one phase at a time**, review the diff, run tests, commit, then move on.

## Kickoff prompt (paste into Cursor chat)

```
Read docs/ml/PLAN_forecasting_mlops.md fully. First, inspect the existing repo
(Dagster code location, dbt_project/, tests/, Dockerfile, docker-compose, .github/workflows,
dependency files) and tell me what you found and any assumptions in the plan that don't
match the repo. Do NOT write code yet. Then implement Phase 0 only, and stop for my review.
Follow the "Rules for the assistant" section strictly.
```

---

## 1. Context (what already exists)

- Pipeline ingests CMHC rental data, Bank of Canada CPI, and Statistics Canada income data.
- Dagster handles ingestion, Pandera validates data, Parquet is the bronze layer, dbt transforms, DuckDB is the warehouse.
- Main analytical model: `dbt_project/models/marts/mart_housing_affordability.sql`. It has rent, annual rent, rent growth, CPI growth, inflation-adjusted rent, income, and rent burden percentage by **year and housing category**.
- Also existing: Docker, pytest, GitHub Actions CI, Power BI dashboard connected to DuckDB over ODBC.
- **Data limitation (must appear in docs and model card):** income is area-level median after-tax income, not student-specific, so rent burden is a general affordability benchmark.
- **Data size warning:** the mart is annual and low-volume (likely dozens to a few hundred rows). The ML design must be honest about this: strong baselines, time-series backtesting, prediction intervals, and a gate that falls back to a baseline when no model beats it.

## 2. Goal

Add a forecasting layer that, whenever new data lands:
1. builds tested features in dbt,
2. backtests baselines and candidate models with a time-series split,
3. tracks runs in MLflow and promotes a champion only if it beats baselines,
4. writes forecasts with prediction intervals to DuckDB,
5. later compares forecasts to actuals (accuracy mart) and checks for drift,
6. exposes everything to Power BI,
7. is covered by pytest and CI.

## 3. Rules for the assistant (Cursor)

1. Inspect before writing. Follow existing naming, folder layout, logging, and config conventions. Where this plan names a path, treat it as a suggestion and adapt to the repo.
2. **Additive changes only.** Do not modify or rename existing models, assets, or tests unless a phase explicitly says so. If something must change, say why first.
3. One phase per session. At the end of each phase: list changed files, how to run, and tests added. Then stop.
4. No network calls in tests or CI. Use small fixtures.
5. Everything deterministic: fixed random seeds, no wall-clock dependence in logic (pass dates in).
6. **No data leakage:** a feature row for year `t` may only use data from years `<= t`.
7. DuckDB allows a single writer. Open connections briefly, close them, and never hold a connection across an asset boundary. Reuse the project's existing DuckDB resource if present.
8. Keep secrets and local artifacts out of git (`mlruns/`, `mlflow/`, `*.duckdb`) via `.gitignore`.
9. Type hints, docstrings on public functions, small pure functions that are easy to unit test.
10. Don't add dependencies beyond those listed in Phase 0 without asking.

## 4. Key definitions

- **Grain:** one row per (year, housing_category) and any geography column the existing mart already has. Call this `entity_key` below; derive it from the mart.
- **Prediction task:** at the end of year `t`, predict **rent growth for year `t+1`** (percent, same unit as the mart's rent growth column) for each entity.
- **Target:** `target_rent_growth_next` = rent growth in year `t+1`.
- **Forecast origin year:** the latest year `t` for which features exist (target is unknown for it).
- **Training rows for a prediction made at origin year T:** feature rows with year `<= T-1` (their targets, years `<= T`, are already realized).
- **Metric units:** MAE and RMSE in percentage points of growth. **MASE** = model MAE / naive MAE (below 1 beats naive).

## 5. Target architecture

```
mart_housing_affordability (existing)
        |
dbt: mart_rent_features            (lags, rolling stats, target, is_forecast_row)
        |
Dagster asset: rent_model_training (baselines + candidates, backtest, MLflow, champion gate)
        |                |
        |                +--> DuckDB ml.model_metrics
        v
Dagster asset: rent_forecasts      (champion -> ml.rent_forecasts with intervals)
        |
dbt: mart_forecast_accuracy        (forecasts vs actuals once they arrive)
        |
Power BI
```

Suggested layout (adapt to repo):

```
<dagster_package>/ml/
    __init__.py
    config.py            # dataclass/pydantic settings, loads ml/config.yaml
    data.py              # read features from DuckDB, split helpers
    baselines.py         # naive, expanding-mean, cpi-pass-through
    models.py            # sklearn + statsmodels candidate wrappers (common fit/predict interface)
    backtest.py          # expanding-window backtest, metrics, residuals
    intervals.py         # empirical residual quantile intervals
    registry.py          # MLflow logging, champion promotion/loading
    drift.py             # PSI / KS drift functions
    assets.py            # Dagster assets + asset checks
ml/config.yaml
dbt_project/models/marts/mart_rent_features.sql (+ .yml)
dbt_project/models/marts/mart_forecast_accuracy.sql (+ .yml)
dbt_project/models/staging or sources: ml source declaration
docs/ml/data_audit.md
docs/ml/model_card.md
tests/ml/...
```

---

## Phase 0: Setup and data audit

**Tasks**
1. Inspect the repo and report the actual structure, DuckDB path/resource, dbt profile, how dbt is run from Dagster (dagster-dbt or CLI), Docker setup, CI workflow, and the exact columns/grain of `mart_housing_affordability`.
2. Add dependencies (pin versions consistent with the repo's tooling): `scikit-learn`, `statsmodels`, `scipy`, `mlflow`, `matplotlib`, `pyyaml`. Update Dockerfile/lockfile as needed.
3. Create `ml/config.yaml` with: `horizon_years: 1`, `min_train_years: 5` (adjust after audit), `interval_quantiles: [0.1, 0.9]`, `promotion_margin: 0.02` (candidate must beat best baseline MAE by 2 percent), `random_seed: 42`, `plausible_growth_range_pp: [-10, 25]`, `psi_warn_threshold: 0.2`.
4. Write a read-only audit script (e.g. `scripts/ml_data_audit.py`) that queries the mart and prints: row count per category, min/max year, missing years per category, null counts for rent growth / CPI growth / income, and number of usable training rows after lagging.
5. Save results to `docs/ml/data_audit.md`, including a recommendation: **pooled model across categories (with category as a feature)** versus per-category models, and the max usable backtest folds.

**Done when:** audit doc exists and the project still builds and passes existing tests.

---

## Phase 1: dbt feature mart

**Create** `mart_rent_features` (materialized as table) selecting from `{{ ref('mart_housing_affordability') }}`.

Columns (names adjustable to match mart naming):
- keys: year, housing_category (+ geography if present)
- `rent`, `rent_growth_pct`, `cpi_growth_pct`, `income`, `income_growth_pct` (compute income growth if absent), `rent_burden_pct`
- `rent_growth_lag1`, `rent_growth_lag2` (window `lag` partitioned by entity, ordered by year)
- `cpi_growth_lag1`, `income_growth_lag1`, `rent_burden_lag1`
- `rent_growth_roll3_mean`: mean of rent growth over the current and previous 2 years (current year included, since it is known at origin)
- `rent_vs_cpi_gap` = rent growth minus CPI growth (current year)
- `target_rent_growth_next` = `lead(rent_growth_pct, 1)` partitioned by entity
- `is_forecast_row` = true when `target_rent_growth_next` is null AND it is the latest year for that entity
- `year_gap_ok`: boolean, true when the next year exists consecutively (guards against missing years making `lead` span a gap); set the target null if the next row is not year+1

**Tests** (`mart_rent_features.yml`):
- unique combination of (year, housing_category[, geography])
- not_null on year/category/rent_growth_pct for rows where `is_forecast_row` is false
- accepted range on growth columns (reuse the plausible range from config)
- custom/singular test: exactly one `is_forecast_row` per entity
- singular test: for any row with a non-null target, the target year equals row year + 1

**Pytest leakage test** (`tests/ml/test_feature_leakage.py`): build a small fixture DuckDB containing a toy mart table, run `dbt build --select mart_rent_features` against it using a test profile, remove the final year from the toy mart, rebuild, and assert all feature columns (not the target) for earlier years are identical.

**Done when:** `dbt build --select mart_rent_features` passes and the leakage test passes.

---

## Phase 2: Baselines and backtest harness (pure Python, no Dagster yet)

**Tasks**
1. `data.py`: function to load feature rows from DuckDB into pandas; function returning (train, test) for a given origin year following the definition in section 4 (train year `<= T-1`, test year `== T`, drop rows with null target from train).
2. `baselines.py` (common interface `fit(train_df)`, `predict(test_df) -> array`):
   - `NaiveBaseline`: predicts next growth = current `rent_growth_pct`
   - `ExpandingMeanBaseline`: mean of the training target per entity (global mean fallback when an entity has no history)
   - `CpiPassThroughBaseline`: predicts next growth = current `cpi_growth_pct`
3. `models.py` candidates with the same interface:
   - `RidgeModel` and `ElasticNetModel` (scikit-learn Pipeline: impute, standardize, one-hot category, estimator; small alpha grids chosen by time-aware inner validation or fixed values from config, never random CV)
   - `GradientBoostingModel` (`GradientBoostingRegressor`, shallow trees, seeded)
   - `EtsModel` per entity using `statsmodels` (`ExponentialSmoothing` on the rent growth series, damped trend; catch fit failures and fall back to naive for that entity, and record the fallback count)
   - Optionally `ArimaModel` with a tiny fixed order, same fallback behavior
4. `backtest.py`: expanding-window loop over origin years from the first year with at least `min_train_years` of training history. For every fold and model record predictions, actuals, and errors. Return a tidy DataFrame (fold_year, entity, model, y_true, y_pred) plus a summary per model: MAE, RMSE, MASE vs naive, mean fold MAE, number of folds, number of fallbacks.
5. `intervals.py`: given backtest residuals of a model, compute empirical quantile offsets (from `interval_quantiles`) and a function to turn a point forecast into (lo, hi). Provide an empirical coverage function (share of backtest actuals inside the interval).

**Tests** (`tests/ml/`):
- fold construction never places a future row in train (property-style check over all origin years)
- baselines return expected values on a hand-built DataFrame
- backtest returns the expected number of folds for a synthetic panel
- on a synthetic series with a clear linear trend, the trend-aware model (ETS) has lower MAE than the expected-mean baseline; on pure noise, no model should beat the expanding mean by the promotion margin (documents the gate)
- interval coverage on synthetic Gaussian noise is within a loose tolerance of the nominal coverage

**Done when:** a script `python -m <pkg>.ml.backtest_cli` prints the leaderboard table from the real DuckDB data.

---

## Phase 3: MLflow tracking and registry

**Tasks**
1. Tracking: SQLite backend (needed for the model registry) at a path from env var `MLFLOW_TRACKING_URI`, default `sqlite:///mlflow/mlflow.db`, artifact root `mlflow/artifacts`. Add `docker-compose` service or volume so state persists; do not require a tracking server for tests (use a temp directory URI).
2. Experiment name `rent_growth_forecast`. Per model, create one run logging:
   - params: model name, hyperparameters, `min_train_years`, horizon, seed, feature list, git commit if available, data fingerprint (row count, max year, hash of the feature table)
   - metrics: overall `mae`, `rmse`, `mase`, `interval_coverage`, `n_folds`, `n_fallbacks`; per-fold MAE as step metrics
   - artifacts: backtest predictions CSV, a PNG plot of backtest predictions vs actuals
3. `registry.py`:
   - Log each fitted candidate (fit on all available training rows) as an MLflow model (`mlflow.sklearn` for sklearn pipelines, a custom `pyfunc` wrapper for statsmodels and baselines, including the interval offsets as an artifact)
   - **Champion rule:** choose the candidate with the lowest mean fold MAE. Promote it only if its MAE is lower than the best baseline MAE by at least `promotion_margin` (relative) AND lower than the current champion's logged MAE on the same data version. Otherwise the champion alias goes to the best baseline (so a forecast is always producible) and `beats_baseline = False` is recorded.
   - Set registered model name `rent_growth_forecaster` with alias `champion`; function `load_champion()` returns a predict-capable object plus its run id and version.

**Tests:** promotion logic as pure function tests (candidate better by margin, candidate better but within margin, equal, worse than current champion); MLflow integration test using a temp tracking URI to confirm a run, metrics, and alias are created.

**Done when:** running the backtest CLI with `--log-mlflow` creates runs visible in `mlflow ui`, and the champion alias is set.

---

## Phase 4: Dagster assets, checks, and DuckDB outputs

**Tasks**
1. Ensure `mart_rent_features` is exposed as a Dagster asset through the project's existing dbt integration, with the right upstream dependency on the existing mart asset.
2. Asset `rent_model_training` (depends on `mart_rent_features`): runs the Phase 2 backtest, Phase 3 logging and promotion; writes per-model results to DuckDB table `ml.model_metrics` with columns: `run_id, trained_at, model_name, is_baseline, is_champion, mae, rmse, mase, interval_coverage, n_folds, data_max_year`. Replace rows for the same `data_max_year` so reruns are idempotent. Attach metadata (champion name, MAE, baseline MAE, beats_baseline) to the materialization.
3. Asset `rent_forecasts` (depends on `rent_model_training`): load champion, predict for rows where `is_forecast_row` is true, build intervals, convert to a rent level (`rent * (1 + yhat/100)`), and write DuckDB table `ml.rent_forecasts`:
   `entity keys, forecast_origin_year, target_year, yhat_growth_pct, yhat_lo_pct, yhat_hi_pct, yhat_rent, naive_yhat_growth_pct, model_name, model_version, mlflow_run_id, beats_baseline, generated_at`.
   Primary key: (entity keys, forecast_origin_year). Idempotent write: delete rows with the same key, then insert. Never overwrite older origin years (they are needed for accuracy tracking).
4. **Asset checks** (Dagster `@asset_check`):
   - `forecast_not_null`: no nulls in forecast/interval columns, interval ordered (lo <= yhat <= hi) (severity ERROR)
   - `forecast_in_plausible_range`: forecasts inside `plausible_growth_range_pp` (ERROR)
   - `model_beats_baseline`: `beats_baseline` is true (severity WARN, not failure, since falling back is a valid outcome)
   - `feature_drift`: PSI (10 quantile bins from training data) and a KS test per key numeric feature (current vs. training distribution); WARN if PSI exceeds `psi_warn_threshold`. Implement the math in `drift.py` with unit tests.
5. Add a job and a schedule or sensor so training and forecasting rerun after the upstream ingestion/dbt assets materialize. Keep it simple: asset-based automation or a weekly schedule, and document the choice.
6. Create the `ml` schema if missing, in an idempotent setup step.

**Tests:** use Dagster's `materialize` with in-memory/temp DuckDB resources on a fixture to confirm both assets run, tables exist with the expected columns, and checks pass/fail as designed (for example, inject an out-of-range forecast and assert the check fails).

**Done when:** materializing the new assets from the Dagster UI populates `ml.model_metrics` and `ml.rent_forecasts` and the checks show up.

---

## Phase 5: Accuracy tracking mart

**Create** dbt model `mart_forecast_accuracy`:
- source: `ml.rent_forecasts` declared as a dbt source (add a `sources` yml entry)
- join forecasts to actual rent growth for `target_year` from `mart_housing_affordability`, only where the actual exists
- columns: keys, forecast_origin_year, target_year, `yhat_growth_pct`, `actual_growth_pct`, `abs_error_pp`, `naive_abs_error_pp`, `beat_naive` (boolean), `within_interval` (boolean), `model_version`
- tests: not_null on keys, accepted values for booleans, relationship back to the forecasts table

Note: until real actuals arrive for a past forecast, this model will be empty for new forecasts. That is expected. Seed the table from the backtest by also writing backtest predictions to `ml.backtest_predictions` (fold_year, entity keys, model, y_true, y_pred), and expose a view that unions backtest and live results with a `source` column (`backtest` / `live`).

**Done when:** `dbt build` passes with the new models and sources.

---

## Phase 6: Tests, CI, and Docker

1. Ensure all new tests live under `tests/ml/` and run with the existing pytest config. Mark anything slow with a marker and keep the default run under a minute.
2. Add a fixture dataset (a small CSV or DuckDB seed, maybe 3 categories x 12 years) with a known, deterministic outcome.
3. **End-to-end CI test:** on the fixture, run feature build, backtest, champion gate, forecast write, and assert: tables exist, forecast row count equals entity count, and the champion decision is as expected. Add a second fixture of pure noise to assert the pipeline falls back to a baseline and sets `beats_baseline = False` without failing.
4. Update the GitHub Actions workflow: install the new dependencies, run pytest, run `dbt build --select mart_rent_features+ mart_forecast_accuracy` against the fixture profile. No network access, no MLflow server (temp URI).
5. Docker: make sure the image includes the new dependencies, and compose persists the `mlflow/` directory as a volume. Document the command to start the MLflow UI.

---

## Phase 7: Power BI and documentation

**Power BI (manual, document the steps in `docs/ml/powerbi.md`):** import `ml.rent_forecasts`, `ml.model_metrics`, `mart_forecast_accuracy`. Suggested visuals:
- line chart of actual rent growth with forecast and the lo/hi band, by category
- table of past forecasts vs actuals with `within_interval`
- cards: champion model, champion MAE vs best-baseline MAE, `beats_baseline` flag
- optional what-if: forecast rent x 12 divided by income (using the latest income figure or a simple trend) as a **clearly labeled scenario**, not a prediction

**Docs:**
- `docs/ml/model_card.md`: problem statement, data used and its limits (annual, small sample, area-level income), target and horizon, features, baselines, candidate models, backtest procedure, results table (fill from the real run), interval method, known limitations, retraining and monitoring approach, how to reproduce.
- README: new "ML layer" section with the architecture diagram from section 5, run commands, and a link to the model card.
- Add a short "Results" paragraph with the real numbers (for example, champion vs naive MAE). Do not fabricate numbers; fill them only from actual runs.

---

## Acceptance checklist (whole feature)

- [ ] `dbt build` passes including `mart_rent_features` and `mart_forecast_accuracy`
- [ ] Leakage test passes
- [ ] Backtest leaderboard compares at least 3 baselines and at least 3 candidates
- [ ] MLflow shows one run per model, with a registered `rent_growth_forecaster` and `champion` alias
- [ ] Pipeline falls back to a baseline champion when no model beats baselines by the margin, and records it
- [ ] `ml.rent_forecasts` has intervals and is idempotent on reruns
- [ ] Asset checks (null/range, beats-baseline, drift) appear in Dagster
- [ ] CI runs everything offline on fixtures
- [ ] Power BI page built and documented
- [ ] Model card and README updated with real numbers and the income limitation

## Optional extensions (only after the checklist is done)

- Add a PyTorch MLP or GRU as one more candidate in `models.py`, logged to MLflow like the others, with an honest comparison.
- Add LightGBM or XGBoost as another candidate.
- Move bronze Parquet and the DuckDB file to cloud storage and run the schedule remotely.
- Feed `ml.rent_forecasts` to the planned "ask the warehouse" LLM layer so it can answer forecast questions.
