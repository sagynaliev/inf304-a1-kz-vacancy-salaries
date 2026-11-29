"""Reproducible requirement analysis and train-only salary regression.

Run from the repository root: python -m scripts.analysis.salary_regression
The saved ID split is the contract shared with the median baseline.
"""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, GroupKFold, KFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "reports/alikhans-analysis/model_input.csv"
DEFAULT_OUTPUT = ROOT / "reports/zhanassyl-analysis"
DEFAULT_SPLIT = ROOT / "reports/aibek-analysis/baseline_split.csv"
TARGET = "advertised_pay_kzt"
CATEGORICAL = ["experience_id", "education_signal", "english_signal", "region"]
NUMERIC = ["publication_year"]
FEATURES = CATEGORICAL + NUMERIC
SEED = 42
EXPERIENCE = ["noExperience", "between1And3", "between3And6", "moreThan6", "noMatter"]
EXPERIENCE_LABELS = ["No experience", "1–3 years", "3–6 years", "Over 6 years", "Does not matter"]
EDUCATION = ["unknown", "higher", "specialized", "vocational", "explicitly_optional", "secondary", "incomplete_higher"]
EDUCATION_LABELS = ["Unknown", "Higher", "Specialized", "Vocational", "Explicitly optional", "Secondary", "Incomplete higher"]


def load_data(path):
    data = pd.read_csv(path, dtype={"vacancy_id": "string"})
    required = {"vacancy_id", TARGET, *FEATURES}
    if not required.issubset(data.columns):
        raise ValueError(f"Missing columns: {sorted(required - set(data.columns))}")
    if data.vacancy_id.isna().any() or not data.vacancy_id.is_unique:
        raise ValueError("vacancy_id must be present and unique")
    data[TARGET] = pd.to_numeric(data[TARGET], errors="raise")
    if not (np.isfinite(data[TARGET]) & data[TARGET].gt(0)).all():
        raise ValueError("Every target must be positive and finite")
    for col in CATEGORICAL:
        data[col] = data[col].fillna("unknown").replace("", "unknown")
    data["publication_year"] = pd.to_numeric(data["publication_year"], errors="raise")
    return data.sort_values("vacancy_id").reset_index(drop=True)


def get_split(data, path):
    """Reuse a supplied/saved ID assignment, failing on drift or partial coverage."""
    if path.exists():
        split = pd.read_csv(path, dtype={"vacancy_id": "string"})
        if set(split.columns) != {"vacancy_id", "split"}:
            raise ValueError("Split CSV requires exactly vacancy_id,split columns")
        if not split.vacancy_id.is_unique or set(split.vacancy_id) != set(data.vacancy_id):
            raise ValueError("Split must contain every input ID exactly once")
        if set(split["split"]) != {"train", "test"}:
            raise ValueError("Split labels must include train and test only")
    else:
        train_ids, test_ids = train_test_split(data.vacancy_id, test_size=0.2, random_state=SEED)
        split = pd.DataFrame({"vacancy_id": data.vacancy_id})
        split["split"] = np.where(split.vacancy_id.isin(test_ids), "test", "train")
        path.parent.mkdir(parents=True, exist_ok=True)
        split.to_csv(path, index=False)
    assignment = split.set_index("vacancy_id")["split"]
    return data.vacancy_id.map(assignment).eq("train").to_numpy()


def make_model():
    numeric = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    categorical = Pipeline([
        ("impute", SimpleImputer(strategy="constant", fill_value="unknown")),
        ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    preprocess = ColumnTransformer([("categorical", categorical, CATEGORICAL), ("numeric", numeric, NUMERIC)])
    ridge = Pipeline([("preprocess", preprocess), ("ridge", Ridge(solver="lsqr"))])
    return TransformedTargetRegressor(regressor=ridge, func=np.log1p, inverse_func=np.expm1)


def fit_models(train, groups=None):
    """This function receives training rows only; neither tuning nor median sees test."""
    folds = KFold(5, shuffle=True, random_state=SEED) if groups is None else GroupKFold(5)
    search = GridSearchCV(
        make_model(), {"regressor__ridge__alpha": [0.1, 1.0, 10.0, 100.0, 1000.0]},
        scoring="neg_mean_absolute_error", cv=folds,
        n_jobs=1, refit=True, error_score="raise",
    )
    search.fit(train[FEATURES], train[TARGET], groups=groups)
    baseline = DummyRegressor(strategy="median").fit(train[FEATURES], train[TARGET])
    return search, baseline


def score(actual, predicted):
    return {"mae_kzt": float(mean_absolute_error(actual, predicted)),
            "rmse_kzt": float(np.sqrt(mean_squared_error(actual, predicted))),
            "r2": float(r2_score(actual, predicted))}


def descriptive_analysis(data, output):
    summaries = []
    for feature in ["experience_id", "education_signal", "english_signal"]:
        groups = data.groupby(feature)[TARGET]
        table = groups.agg(n="size", median_kzt="median", mean_kzt="mean")
        table["q1_kzt"], table["q3_kzt"] = groups.quantile(.25), groups.quantile(.75)
        table = table.reset_index().rename(columns={feature: "category"})
        table.insert(0, "feature", feature)
        summaries.append(table)
    pd.concat(summaries).to_csv(output / "requirement_summary.csv", index=False)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.titleweight": "bold"})
    rng = np.random.default_rng(SEED)
    xmap = {name: i for i, name in enumerate(EXPERIENCE)}
    x = data.experience_id.map(xmap).to_numpy(dtype=float) + rng.uniform(-.23, .23, len(data))
    fig, ax = plt.subplots(figsize=(11, 6.2), layout="constrained")
    for label, color in [("unknown", "#95A4B3"), ("mentioned", "#D97924"), ("explicitly_not_required", "#4D73BA")]:
        mask = data.english_signal.eq(label)
        if mask.any():
            ax.scatter(x[mask], data.loc[mask, TARGET], s=24, alpha=.6, color=color,
                       label=f"English: {label.replace('_', ' ')} (n={mask.sum()})", edgecolors="none")
    medians = data.groupby("experience_id")[TARGET].median().reindex(EXPERIENCE)
    ax.scatter(range(len(EXPERIENCE)), medians, s=115, marker="D", color="#14334B", label="Group median", zorder=4)
    counts = data.experience_id.value_counts()
    ax.set_xticks(range(len(EXPERIENCE)), [f"{label}\n(n={counts.get(key, 0)})" for key, label in zip(EXPERIENCE, EXPERIENCE_LABELS)])
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set(title="Experience requirements and advertised pay", ylabel="Advertised amount (KZT, log scale)")
    ax.grid(axis="y", alpha=.18)
    ax.legend(loc="lower left", fontsize=9)
    fig.savefig(output / "experience_pay_scatter.png", dpi=180)
    plt.close(fig)

    groups = data.groupby(["education_signal", "experience_id"])[TARGET]
    cells = groups.agg(n="size", median_kzt="median").reset_index()
    cells.to_csv(output / "education_experience_cells.csv", index=False)
    med = cells.pivot(index="education_signal", columns="experience_id", values="median_kzt").reindex(index=EDUCATION, columns=EXPERIENCE)
    counts = cells.pivot(index="education_signal", columns="experience_id", values="n").reindex(index=EDUCATION, columns=EXPERIENCE).fillna(0)
    fig, ax = plt.subplots(figsize=(11, 6.2), layout="constrained")
    cmap = plt.get_cmap("YlGnBu").copy()
    cmap.set_bad("#EEF1F4")
    chart = ax.imshow(np.ma.masked_invalid(med.to_numpy() / 1000), cmap=cmap, vmin=0, vmax=np.nanmax(med.to_numpy()) / 1000, aspect="auto")
    for row in range(len(EDUCATION)):
        for col in range(len(EXPERIENCE)):
            n, value = int(counts.iloc[row, col]), med.iloc[row, col]
            label = "No data" if n == 0 else f"{value / 1000:,.0f}k\n(n={n})" + ("*" if n < 10 else "")
            ax.text(col, row, label, ha="center", va="center", fontsize=10,
                    color="white" if n and value > np.nanmax(med.to_numpy()) * .6 else "#14334B")
    ax.set_xticks(range(len(EXPERIENCE)), EXPERIENCE_LABELS)
    ax.set_yticks(range(len(EDUCATION)), EDUCATION_LABELS)
    ax.set_title("Median advertised pay by education signal and experience", pad=14)
    ax.set_xlabel("* Fewer than 10 listings: descriptive only. Unknown means no detected signal.", labelpad=16, fontsize=10)
    fig.colorbar(chart, ax=ax, shrink=.8, label="Median advertised amount (thousand KZT)")
    fig.savefig(output / "education_experience_heatmap.png", dpi=180)
    plt.close(fig)


def run(input_path=DEFAULT_INPUT, output=DEFAULT_OUTPUT, split_path=None):
    output.mkdir(parents=True, exist_ok=True)
    data = load_data(input_path)
    split_path = split_path or DEFAULT_SPLIT
    if not split_path.is_file():
        raise FileNotFoundError(f"Shared Aibek split is missing: {split_path}")
    train_mask = get_split(data, split_path)
    shared_split_path = output / "shared_split.csv"
    split = pd.read_csv(split_path, dtype={"vacancy_id": "string"})
    split.sort_values("vacancy_id").to_csv(shared_split_path, index=False)
    train, test = data.loc[train_mask], data.loc[~train_mask]
    if len(train) < 10 or len(test) < 2:
        raise ValueError("Need at least 10 training and 2 test rows")
    search, baseline = fit_models(train)
    metrics, predictions = [], []
    for name, part in [("train", train), ("test", test)]:
        pred = part[["vacancy_id", TARGET]].copy()
        pred["split"] = name
        for model_name, model in [("median_baseline", baseline), ("log_ridge", search)]:
            values = model.predict(part[FEATURES])
            pred[f"{model_name}_prediction_kzt"] = values
            metrics.append({"model": model_name, "split": name, "n": len(part), **score(part[TARGET], values)})
        predictions.append(pred)
    metrics = pd.DataFrame(metrics)
    metrics.to_csv(output / "metrics.csv", index=False)
    all_predictions = pd.concat(predictions).sort_values("vacancy_id")
    all_predictions.to_csv(output / "predictions.csv", index=False)
    all_predictions.loc[all_predictions.split.eq("test"), ["vacancy_id", "log_ridge_prediction_kzt"]].rename(
        columns={"log_ridge_prediction_kzt": "predicted_pay_kzt"}
    ).to_csv(output / "model_test_predictions.csv", index=False)
    pd.DataFrame({"alpha": [p["regressor__ridge__alpha"] for p in search.cv_results_["params"]],
                  "mean_cv_mae_kzt": -search.cv_results_["mean_test_score"],
                  "std_cv_mae_kzt": search.cv_results_["std_test_score"]}).to_csv(output / "training_cv.csv", index=False)
    fitted = search.best_estimator_.regressor_
    pd.DataFrame({"encoded_feature": fitted.named_steps["preprocess"].get_feature_names_out(),
                  "log_target_coefficient": fitted.named_steps["ridge"].coef_}).to_csv(output / "ridge_coefficients.csv", index=False)
    manifest = {"input": str(input_path.relative_to(ROOT)) if input_path.is_relative_to(ROOT) else input_path.name,
                "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
                "split_sha256": hashlib.sha256(shared_split_path.read_bytes()).hexdigest(),
                "split_method": "Aibek's saved vacancy_id assignment, 80/20, seed 42",
                "team_split_status": "Confirmed: uses Aibek's baseline_split.csv",
                "seed": SEED, "n": len(data), "n_train": len(train), "n_test": len(test),
                "features": FEATURES, "target": TARGET, "baseline_train_median_kzt": float(train[TARGET].median()),
                "best_alpha": search.best_params_["regressor__ridge__alpha"],
                "cv": "5 shuffled training-only folds, seed 42; minimize MAE on original KZT scale",
                "versions": {"python": platform.python_version(), "pandas": pd.__version__,
                             "numpy": np.__version__, "scikit_learn": sklearn.__version__, "matplotlib": matplotlib.__version__}}
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    descriptive_analysis(data, output)
    print(metrics.to_string(index=False))
    print(f"Train median: {train[TARGET].median():,.0f} KZT. Selected alpha: {manifest['best_alpha']}")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--split", type=Path, help="Optional existing vacancy_id,split CSV shared with Aibek")
    args = parser.parse_args()
    if args.split is not None and not args.split.is_file():
        parser.error("--split must point to an existing shared split CSV")
    run(args.input.resolve(), args.output.resolve(), args.split.resolve() if args.split else None)
