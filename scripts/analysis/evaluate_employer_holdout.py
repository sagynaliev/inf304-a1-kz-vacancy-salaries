"""Compare both salary models on the same held-out employer groups."""

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from scripts.analysis.salary_regression import DEFAULT_INPUT, DEFAULT_OUTPUT, FEATURES, ROOT, SEED, TARGET, fit_models, load_data, score


def main():
    data = load_data(DEFAULT_INPUT)
    employers = pd.read_csv(
        ROOT / "reports/preparation/rabota_kz_clean_with_wages.csv",
        usecols=["vacancy_id", "employer"],
        dtype="string",
    )
    data = data.merge(employers, on="vacancy_id", how="left", validate="one_to_one", indicator=True)
    if not data["_merge"].eq("both").all():
        raise ValueError("Every model vacancy needs a matching preparation row")
    names = data["employer"].str.casefold().str.split().str.join(" ").replace("", pd.NA)
    groups = ("employer:" + names).fillna("vacancy:" + data["vacancy_id"])
    train_idx, test_idx = next(GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED).split(data, groups=groups))
    train, test = data.iloc[train_idx], data.iloc[test_idx]
    train_groups, test_groups = groups.iloc[train_idx], groups.iloc[test_idx]
    if set(train_groups) & set(test_groups):
        raise ValueError("An employer group appears on both sides of the holdout")
    ridge, baseline = fit_models(train, groups=train_groups)
    rows = [
        {
            "model": name,
            "n_train": len(train),
            "n_test": len(test),
            "missing_employer_rows": int(names.isna().sum()),
            "best_alpha": alpha,
            **score(test[TARGET], model.predict(test[FEATURES])),
        }
        for name, model, alpha in [
            ("median_baseline", baseline, None),
            ("log_ridge", ridge, ridge.best_params_["regressor__ridge__alpha"]),
        ]
    ]
    metrics = pd.DataFrame(rows)
    DEFAULT_OUTPUT.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(DEFAULT_OUTPUT / "employer_holdout_metrics.csv", index=False)
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
