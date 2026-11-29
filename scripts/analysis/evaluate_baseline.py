"""Evaluate the median baseline and optionally compare a regression model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

import pandas as pd

from src.baseline import ID, TARGET, load_model_input, run_baseline

DEFAULT_INPUT = Path("reports/alikhans-analysis/model_input.csv")
DEFAULT_OUTPUT = Path("reports/aibek-analysis")


def metrics_table(result: dict) -> pd.DataFrame:
    rows = []
    for key in ("baseline", "model"):
        metrics = result[key]
        if metrics is None:
            continue
        rows.append({
            "model": metrics["model"],
            "n_train": result["dataset"]["n_train"],
            "n_test": result["dataset"]["n_test"],
            "prediction_kzt": metrics.get("prediction_kzt"),
            "mae_kzt": metrics["mae_kzt"],
            "rmse_kzt": metrics["rmse_kzt"],
            "r2": metrics["r2"],
            "medae_kzt": metrics["medae_kzt"],
        })
    return pd.DataFrame(rows)


def comparison_table(result: dict) -> Optional[pd.DataFrame]:
    comparison = result["comparison"]
    if comparison is None or comparison["status"] != "compared_on_identical_test_set":
        return None
    baseline = result["baseline"]
    model = result["model"]
    return pd.DataFrame([{
        "model": comparison["model"],
        "baseline_mae_kzt": baseline["mae_kzt"],
        "model_mae_kzt": model["mae_kzt"],
        "mae_improvement_kzt": comparison["mae_improvement_kzt"],
        "mae_improvement_share": comparison["mae_improvement_share"],
        "baseline_rmse_kzt": baseline["rmse_kzt"],
        "model_rmse_kzt": model["rmse_kzt"],
        "baseline_r2": baseline["r2"],
        "model_r2": model["r2"],
        "beats_baseline_mae": comparison["beats_baseline_mae"],
        "beats_baseline_rmse": comparison["beats_baseline_rmse"],
        "test_ids_match": comparison["test_ids_match"],
    }])


def print_result(result: dict) -> None:
    dataset = result["dataset"]
    baseline = result["baseline"]
    print(
        f"Rows: {dataset['rows']:,}; train: {dataset['n_train']:,}; "
        f"test: {dataset['n_test']:,} (seed={dataset['seed']})"
    )
    print(f"Baseline median from training data: {baseline['prediction_kzt']:,.0f} KZT")
    print(
        f"Baseline MAE: {baseline['mae_kzt']:,.0f} KZT; RMSE: {baseline['rmse_kzt']:,.0f} KZT; "
        f"R2: {baseline['r2']:.4f}; MedAE: {baseline['medae_kzt']:,.0f} KZT"
    )
    leakage = result["leakage"]
    print(f"Leakage checks: {leakage['status']}; split overlap: {leakage['split_overlap']}")
    comparison = result["comparison"]
    if comparison["status"] == "compared_on_identical_test_set":
        print(
            f"{comparison['model']} MAE: {comparison['model_mae_kzt']:,.0f} KZT; "
            f"improvement over baseline: {comparison['mae_improvement_kzt']:,.0f} KZT "
            f"({comparison['mae_improvement_share']:.1%}); "
            f"beats baseline: {comparison['beats_baseline_mae']}"
        )
    else:
        print("Model comparison: BLOCKED — no model predictions file was supplied.")
        print(comparison["note"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--model-predictions",
        type=Path,
        help=(
            "Optional CSV with vacancy_id and predicted_pay_kzt for exactly the "
            "test IDs written to baseline_split.csv"
        ),
    )
    parser.add_argument("--prediction-column", default="predicted_pay_kzt")
    parser.add_argument("--model-name", default="zhanassyl_regression")
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    data = load_model_input(args.model_input)
    predictions = None
    if args.model_predictions is not None:
        predictions = pd.read_csv(args.model_predictions, dtype={ID: "string"})

    result = run_baseline(
        data,
        test_size=args.test_size,
        seed=args.seed,
        model_predictions=predictions,
        prediction_column=args.prediction_column,
        model_name=args.model_name,
    )

    args.output.mkdir(parents=True, exist_ok=True)
    result["split"].to_csv(args.output / "baseline_split.csv", index=False)
    metrics_table(result).to_csv(args.output / "baseline_metrics.csv", index=False)
    result["test_predictions"].to_csv(
        args.output / "baseline_test_predictions.csv", index=False
    )
    comparison = comparison_table(result)
    if comparison is not None:
        comparison.to_csv(args.output / "model_comparison.csv", index=False)
    summary = {key: value for key, value in result.items() if key not in {"split", "test_predictions"}}
    (args.output / "baseline_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print_result(result)
    print(f"Saved baseline outputs to {args.output}")
    print(f"Regression target: {TARGET}")


if __name__ == "__main__":
    main()
