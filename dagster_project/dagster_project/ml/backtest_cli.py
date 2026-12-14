"""Command-line entry point for the Phase 2 backtest."""

from __future__ import annotations

import argparse
from pathlib import Path

from .backtest import backtest, default_model_factories
from .data import load_features


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Backtest rent-growth forecasting models."
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/warehouse/ottawa_housing.duckdb"),
    )
    parser.add_argument("--min-train-years", type=int, default=5)
    return parser.parse_args()


def main() -> None:
    """Load features, run the backtest, and print the leaderboard."""
    args = parse_args()
    features = load_features(args.database)
    _, leaderboard = backtest(
        features,
        default_model_factories(),
        min_train_years=args.min_train_years,
    )
    print(leaderboard.to_string(index=False))


if __name__ == "__main__":
    main()
