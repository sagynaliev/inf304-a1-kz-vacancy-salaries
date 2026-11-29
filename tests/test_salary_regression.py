import numpy as np
import pandas as pd
import pytest

from scripts.analysis.salary_regression import DEFAULT_SPLIT, FEATURES, ROOT, TARGET, fit_models, get_split, load_data, score


def sample_data(n=30):
    return pd.DataFrame({
        "vacancy_id": [f"v{i:03}" for i in range(n)],
        "experience_id": ["noExperience", "between1And3"] * (n // 2),
        "education_signal": ["unknown"] * n,
        "english_signal": ["unknown"] * n,
        "region": ["Almaty city"] * n,
        "publication_year": [2026] * n,
        TARGET: np.arange(n, dtype=float) * 1000 + 100000,
    })


def test_saved_split_is_exhaustive_disjoint_and_survives_reordering(tmp_path):
    data = sample_data()
    path = tmp_path / "split.csv"
    mask = get_split(data, path)
    assert mask.sum() == 24
    assert (~mask).sum() == 6
    shuffled = data.sample(frac=1, random_state=10)
    mask2 = get_split(shuffled, path)
    assert set(data.loc[mask, "vacancy_id"]) == set(shuffled.loc[mask2, "vacancy_id"])
    another = get_split(data, tmp_path / "split2.csv")
    np.testing.assert_array_equal(mask, another)


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "wrong_label"])
def test_split_rejects_mismatched_or_invalid_rows(tmp_path, corruption):
    data = sample_data()
    path = tmp_path / "split.csv"
    get_split(data, path)
    split = pd.read_csv(path)
    if corruption == "missing":
        split = split.iloc[:-1]
    elif corruption == "duplicate":
        split.loc[1, "vacancy_id"] = split.loc[0, "vacancy_id"]
    else:
        split.loc[0, "split"] = "validation"
    split.to_csv(path, index=False)
    with pytest.raises(ValueError):
        get_split(data, path)


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_invalid_targets_fail_instead_of_silently_changing_sample(tmp_path, bad):
    data = sample_data()
    data.loc[0, TARGET] = bad
    path = tmp_path / "input.csv"
    data.to_csv(path, index=False)
    with pytest.raises(ValueError, match="positive and finite"):
        load_data(path)


def test_training_only_median_and_unseen_test_categories(tmp_path):
    data = sample_data()
    train = data.iloc[:20].copy()
    test = data.iloc[20:].copy()
    test[TARGET] = 10_000_000
    test["region"] = "Region absent from training"
    test["education_signal"] = "Unseen category"
    search, baseline = fit_models(train)
    assert baseline.constant_.item() == train[TARGET].median()
    assert baseline.constant_.item() != pd.concat([train, test])[TARGET].median()
    assert np.isfinite(search.predict(test[FEATURES])).all()
    enc = search.best_estimator_.regressor_.named_steps["preprocess"].named_transformers_["categorical"].named_steps["encode"]
    assert "Unseen category" not in enc.categories_[1]
    assert "Region absent from training" not in enc.categories_[3]


def test_target_and_salary_proxies_are_excluded():
    assert not {TARGET, "salary_from", "salary_to", "salary_disclosed", "vacancy_id", "published_at"} & set(FEATURES)


def test_metrics_use_original_kzt_scale():
    result = score([100000, 300000], [200000, 200000])
    assert result == {"mae_kzt": 100000., "rmse_kzt": 100000., "r2": 0.}


def test_committed_model_and_baseline_use_identical_test_ids():
    aibek = pd.read_csv(DEFAULT_SPLIT, dtype={"vacancy_id": "string"})
    zhanassyl = pd.read_csv(ROOT / "reports/zhanassyl-analysis/shared_split.csv", dtype={"vacancy_id": "string"})
    predictions = pd.read_csv(ROOT / "reports/zhanassyl-analysis/model_test_predictions.csv", dtype={"vacancy_id": "string"})
    assert aibek.vacancy_id.is_unique and zhanassyl.vacancy_id.is_unique
    pd.testing.assert_frame_equal(aibek.sort_values("vacancy_id").reset_index(drop=True), zhanassyl)
    assert predictions.vacancy_id.is_unique
    assert set(predictions.vacancy_id) == set(aibek.loc[aibek.split.eq("test"), "vacancy_id"])
