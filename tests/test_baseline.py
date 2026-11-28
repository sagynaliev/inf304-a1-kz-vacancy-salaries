import numpy as np
import pandas as pd
import pytest

from src.baseline import (
    ID,
    TARGET,
    align_predictions,
    evaluate_predictions,
    load_model_input,
    make_split,
    median_baseline,
    run_baseline,
    validate_model_input,
)


def make_model_frame(n=10):
    return pd.DataFrame({
        ID: [f"v{index:02d}" for index in range(n)],
        TARGET: [100.0 * (index + 1) for index in range(n)],
        "publication_year": [2026] * n,
        "region": ["Almaty city"] * n,
        "avg_monthly_wage_kzt": [600000.0] * n,
        "experience_id": ["noMatter"] * n,
        "education_signal": ["unknown"] * n,
        "english_signal": ["unknown"] * n,
    })


def test_validate_rejects_duplicate_ids():
    frame = make_model_frame()
    frame.loc[1, ID] = frame.loc[0, ID]
    with pytest.raises(ValueError, match="repeated"):
        validate_model_input(frame)


def test_validate_rejects_nonpositive_target():
    frame = make_model_frame()
    frame.loc[0, TARGET] = 0
    with pytest.raises(ValueError, match="positive"):
        validate_model_input(frame)


def test_split_is_deterministic_disjoint_and_complete():
    frame = validate_model_input(make_model_frame(20))
    first = make_split(frame, test_size=0.25, seed=7)
    second = make_split(frame, test_size=0.25, seed=7)
    pd.testing.assert_frame_equal(first, second)
    assert len(first) == 20
    assert first[ID].is_unique
    assert set(first.split) == {"train", "test"}
    assert first.split.eq("test").sum() == 5
    assert not set(first.loc[first.split.eq("train"), ID]) & set(
        first.loc[first.split.eq("test"), ID]
    )


def test_split_changes_with_seed_but_keeps_sizes():
    frame = validate_model_input(make_model_frame(20))
    first = make_split(frame, seed=1)
    second = make_split(frame, seed=2)
    assert first.split.eq("test").sum() == second.split.eq("test").sum() == 4
    assert set(first.loc[first.split.eq("test"), ID]) != set(
        second.loc[second.split.eq("test"), ID]
    )


def test_median_baseline_uses_training_median():
    assert median_baseline([100.0, 200.0, 900.0]) == 200.0


def test_evaluate_predictions_known_values():
    metrics = evaluate_predictions([10, 20, 30], [12, 18, 33])
    assert metrics["n"] == 3
    assert metrics["mae_kzt"] == pytest.approx(7 / 3)
    assert metrics["rmse_kzt"] == pytest.approx(np.sqrt(17 / 3))
    assert metrics["r2"] == pytest.approx(1 - 17 / 200)
    assert metrics["medae_kzt"] == 2
    assert metrics["mean_error_kzt"] == pytest.approx(-1)


def test_align_predictions_orders_and_checks_test_ids():
    test_ids = ["v02", "v00"]
    predictions = pd.DataFrame({
        ID: ["v00", "v02"],
        "predicted_pay_kzt": [200.0, 300.0],
    })
    assert align_predictions(test_ids, predictions).tolist() == [300.0, 200.0]

    missing = predictions.iloc[[0]]
    with pytest.raises(ValueError, match="missing=1"):
        align_predictions(test_ids, missing)

    extra = pd.concat([
        predictions,
        pd.DataFrame({ID: ["v99"], "predicted_pay_kzt": [1.0]}),
    ], ignore_index=True)
    with pytest.raises(ValueError, match="extra=1"):
        align_predictions(test_ids, extra)


def test_align_predictions_rejects_nonpositive_values():
    predictions = pd.DataFrame({ID: ["v00"], "predicted_pay_kzt": [0.0]})
    with pytest.raises(ValueError, match="positive"):
        align_predictions(["v00"], predictions)


def test_baseline_prediction_does_not_depend_on_test_target():
    frame = make_model_frame(20)
    first = run_baseline(frame, seed=3)
    changed = frame.copy()
    changed.loc[changed[ID].isin(first["test_predictions"][ID]), TARGET] = 999999.0
    second = run_baseline(changed, seed=3)
    assert first["baseline"]["prediction_kzt"] == second["baseline"]["prediction_kzt"]
    assert first["leakage"]["status"] == "passed"


def test_comparison_uses_identical_test_rows_and_can_beat_baseline():
    frame = make_model_frame(20)
    baseline = run_baseline(frame, seed=5)
    test = baseline["test_predictions"]
    perfect = test[[ID, TARGET]].rename(columns={TARGET: "predicted_pay_kzt"})
    compared = run_baseline(
        frame,
        seed=5,
        model_predictions=perfect,
        model_name="perfect_test_model",
    )
    assert compared["comparison"]["status"] == "compared_on_identical_test_set"
    assert compared["model"]["mae_kzt"] == pytest.approx(0)
    assert compared["comparison"]["beats_baseline_mae"] is True
    assert compared["comparison"]["test_ids_match"] is True


def test_comparison_is_blocked_without_model_predictions():
    result = run_baseline(make_model_frame(10), seed=1)
    assert result["comparison"]["status"] == "blocked_model_predictions_not_available"
    assert result["model"] is None


def test_real_model_input_baseline_is_reproducible():
    frame = load_model_input("reports/alikhans-analysis/model_input.csv")
    result = run_baseline(frame, seed=42)
    assert result["dataset"] == {
        "rows": 918,
        "target": TARGET,
        "seed": 42,
        "test_size": 0.2,
        "n_train": 734,
        "n_test": 184,
    }
    assert result["baseline"]["prediction_kzt"] == 300000.0
    assert result["baseline"]["mae_kzt"] == pytest.approx(187512.41847826086)
    assert result["baseline"]["rmse_kzt"] == pytest.approx(306217.7187221128)
    assert result["baseline"]["r2"] == pytest.approx(-0.06865695123292603)
    assert result["leakage"]["status"] == "passed"
    assert result["leakage"]["split_overlap"] == 0
    assert result["leakage"]["all_rows_assigned_once"] is True
