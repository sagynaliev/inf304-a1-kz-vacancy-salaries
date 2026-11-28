"""A reproducible median baseline for advertised pay in KZT.

The baseline predicts the median of the *training* target for every test row.
It is deliberately simple: a regression model should beat its test MAE before
it is treated as useful. The fixed split file lets the model owner evaluate on
exactly the same rows.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence

import numpy as np
import pandas as pd

ID = "vacancy_id"
TARGET = "advertised_pay_kzt"
PREDICTORS = [
    "publication_year",
    "region",
    "avg_monthly_wage_kzt",
    "experience_id",
    "education_signal",
    "english_signal",
]


def load_model_input(path: str | Path) -> pd.DataFrame:
    """Read Zhanassyl's model input with the vacancy ID kept as text."""
    return pd.read_csv(path, dtype={ID: "string"})


def validate_model_input(df: pd.DataFrame) -> pd.DataFrame:
    """Validate identity, target and required columns before splitting."""
    required = {ID, TARGET}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing model-input columns: {', '.join(sorted(missing))}")

    clean = df.copy()
    clean[ID] = clean[ID].astype("string")
    if clean[ID].isna().any() or clean[ID].str.strip().eq("").any():
        raise ValueError("Every model-input row needs a nonblank vacancy_id")
    duplicates = int(clean[ID].duplicated().sum())
    if duplicates:
        raise ValueError(f"Model input has {duplicates} repeated vacancy_id values")

    target = pd.to_numeric(clean[TARGET], errors="coerce")
    invalid = target.isna() | ~np.isfinite(target) | target.le(0)
    if invalid.any():
        examples = clean.loc[invalid, ID].head(5).tolist()
        raise ValueError(
            f"Target must be positive and finite; invalid rows: {examples}"
        )
    clean[TARGET] = target.astype(float)
    return clean


def make_split(
    df: pd.DataFrame,
    test_size: float = 0.2,
    seed: int = 42,
) -> pd.DataFrame:
    """Create a deterministic, disjoint 80/20 split keyed by vacancy ID."""
    if not 0 < test_size < 1:
        raise ValueError("test_size must be between 0 and 1")
    ids = np.sort(df[ID].astype(str).unique())
    if len(ids) < 2:
        raise ValueError("At least two vacancies are needed for a train/test split")
    n_test = int(round(len(ids) * test_size))
    n_test = min(max(n_test, 1), len(ids) - 1)
    rng = np.random.default_rng(seed)
    shuffled = ids[rng.permutation(len(ids))]
    test_ids = set(shuffled[:n_test].tolist())
    return pd.DataFrame({
        ID: ids,
        "split": ["test" if vacancy_id in test_ids else "train" for vacancy_id in ids],
    })


def median_baseline(train_targets: Sequence[float]) -> float:
    """Median of the training target, used for every test prediction."""
    values = np.asarray(train_targets, dtype=float)
    if values.size == 0:
        raise ValueError("The training target is empty")
    if not np.isfinite(values).all():
        raise ValueError("The training target contains non-finite values")
    return float(np.median(values))


def evaluate_predictions(
    actual: Sequence[float],
    predicted: Sequence[float],
) -> Dict[str, Any]:
    """Compute MAE, RMSE, R² and median absolute error on one test set."""
    actual_values = np.asarray(actual, dtype=float)
    predicted_values = np.asarray(predicted, dtype=float)
    if actual_values.size == 0:
        raise ValueError("The test set is empty")
    if actual_values.shape != predicted_values.shape:
        raise ValueError("Actual and predicted arrays must have the same length")
    if not np.isfinite(actual_values).all() or not np.isfinite(predicted_values).all():
        raise ValueError("Actual and predicted values must be finite")
    if (predicted_values <= 0).any():
        raise ValueError("Predicted salaries must be positive")

    errors = actual_values - predicted_values
    absolute = np.abs(errors)
    ss_res = float(np.sum(errors ** 2))
    ss_tot = float(np.sum((actual_values - actual_values.mean()) ** 2))
    return {
        "n": int(actual_values.size),
        "mae_kzt": float(absolute.mean()),
        "rmse_kzt": float(np.sqrt(np.mean(errors ** 2))),
        "r2": float(1 - ss_res / ss_tot) if ss_tot > 0 else None,
        "medae_kzt": float(np.median(absolute)),
        "mean_error_kzt": float(errors.mean()),
    }


def align_predictions(
    test_ids: Iterable[str],
    predictions: pd.DataFrame,
    prediction_column: str = "predicted_pay_kzt",
) -> np.ndarray:
    """Return model predictions ordered exactly like the fixed test IDs."""
    required = {ID, prediction_column}
    missing_columns = required - set(predictions.columns)
    if missing_columns:
        raise ValueError(
            f"Prediction file is missing columns: {', '.join(sorted(missing_columns))}"
        )
    frame = predictions[[ID, prediction_column]].copy()
    frame[ID] = frame[ID].astype("string")
    if frame[ID].isna().any() or frame[ID].duplicated().any():
        raise ValueError("Prediction IDs must be nonblank and unique")

    expected = [str(vacancy_id) for vacancy_id in test_ids]
    expected_set = set(expected)
    provided_set = set(frame[ID].tolist())
    missing = expected_set - provided_set
    extra = provided_set - expected_set
    if missing or extra:
        raise ValueError(
            "Model predictions must cover exactly the fixed test set; "
            f"missing={len(missing)}, extra={len(extra)}"
        )

    values = pd.to_numeric(frame[prediction_column], errors="coerce")
    if values.isna().any() or not np.isfinite(values).all():
        raise ValueError("Predicted salaries must be finite numbers")
    if values.le(0).any():
        raise ValueError("Predicted salaries must be positive")
    lookup = dict(zip(frame[ID], values.astype(float)))
    return np.array([lookup[vacancy_id] for vacancy_id in expected], dtype=float)


def _leakage_checks(df: pd.DataFrame, split: pd.DataFrame) -> Dict[str, Any]:
    train_ids = set(split.loc[split.split.eq("train"), ID])
    test_ids = set(split.loc[split.split.eq("test"), ID])
    all_ids = set(df[ID].astype(str))
    return {
        "duplicate_vacancy_ids": int(df[ID].duplicated().sum()),
        "split_overlap": len(train_ids & test_ids),
        "all_rows_assigned_once": len(train_ids | test_ids) == len(all_ids) == len(df),
        "train_rows": len(train_ids),
        "test_rows": len(test_ids),
        "target_in_predictors": TARGET in PREDICTORS,
        "predictors_used_by_baseline": [],
        "baseline_fitted_on": "training target only",
        "status": "passed"
        if not df[ID].duplicated().any()
        and not (train_ids & test_ids)
        and len(train_ids | test_ids) == len(all_ids) == len(df)
        else "failed",
    }


def run_baseline(
    df: pd.DataFrame,
    *,
    test_size: float = 0.2,
    seed: int = 42,
    model_predictions: Optional[pd.DataFrame] = None,
    prediction_column: str = "predicted_pay_kzt",
    model_name: str = "regression_model",
) -> Dict[str, Any]:
    """Run the median baseline and optionally compare a model on the same test set."""
    data = validate_model_input(df)
    split = make_split(data, test_size=test_size, seed=seed)
    merged = data.merge(split, on=ID, how="left", validate="one_to_one")
    if merged.split.isna().any():
        raise ValueError("A vacancy was not assigned to a split")

    train = merged.loc[merged.split.eq("train")]
    test = merged.loc[merged.split.eq("test")]
    baseline_value = median_baseline(train[TARGET])
    baseline_predictions = np.full(len(test), baseline_value, dtype=float)
    baseline_metrics = evaluate_predictions(test[TARGET], baseline_predictions)

    test_output = test[[ID, TARGET]].copy()
    test_output["predicted_pay_kzt"] = baseline_predictions
    test_output["residual_kzt"] = test_output[TARGET] - test_output["predicted_pay_kzt"]

    result: Dict[str, Any] = {
        "dataset": {
            "rows": int(len(data)),
            "target": TARGET,
            "seed": int(seed),
            "test_size": float(test_size),
            "n_train": int(len(train)),
            "n_test": int(len(test)),
        },
        "baseline": {
            "model": "median_baseline",
            "prediction_kzt": baseline_value,
            **baseline_metrics,
        },
        "model": None,
        "comparison": None,
        "leakage": _leakage_checks(data, split),
        "split": split,
        "test_predictions": test_output,
    }

    if model_predictions is not None:
        predicted = align_predictions(
            test[ID].tolist(), model_predictions, prediction_column=prediction_column
        )
        model_metrics = evaluate_predictions(test[TARGET], predicted)
        improvement = baseline_metrics["mae_kzt"] - model_metrics["mae_kzt"]
        result["model"] = {"model": model_name, **model_metrics}
        result["comparison"] = {
            "status": "compared_on_identical_test_set",
            "model": model_name,
            "baseline_mae_kzt": baseline_metrics["mae_kzt"],
            "model_mae_kzt": model_metrics["mae_kzt"],
            "mae_improvement_kzt": improvement,
            "mae_improvement_share": improvement / baseline_metrics["mae_kzt"],
            "beats_baseline_mae": bool(improvement > 0),
            "beats_baseline_rmse": bool(model_metrics["rmse_kzt"] < baseline_metrics["rmse_kzt"]),
            "test_ids_match": True,
        }
    else:
        result["comparison"] = {
            "status": "blocked_model_predictions_not_available",
            "note": (
                "Provide a CSV with vacancy_id and predicted_pay_kzt for exactly "
                "the test IDs in baseline_split.csv."
            ),
        }
    return result
