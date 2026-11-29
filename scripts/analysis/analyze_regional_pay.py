"""Export comparable-currency advertised pay summaries and regression inputs."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "reports/preparation/rabota_kz_clean_with_wages.csv"
OUTPUT = ROOT / "reports/alikhans-analysis"
EDUCATION = {
    "высшее": "higher",
    "специальное / профильное": "specialized",
    "среднее специальное / послесреднее": "vocational",
    "не обязательно / не требуется": "explicitly_optional",
    "среднее": "secondary",
    "незаконченное высшее": "incomplete_higher",
}


def main():
    vacancies = pd.read_csv(INPUT, dtype={"vacancy_id": "string"})
    assert vacancies.vacancy_id.is_unique
    salary = vacancies[["salary_from", "salary_to"]].mean(axis=1)
    eligible = vacancies.currency.eq("KZT") & salary.gt(0) & np.isfinite(salary)
    ads = vacancies.loc[eligible].copy()
    ads["advertised_pay_kzt"] = salary.loc[eligible]
    ads["education_signal"] = ads.education_level.map(EDUCATION).fillna("unknown")
    ads["english_signal"] = ads.english_mentioned.map(
        {True: "mentioned", False: "explicitly_not_required"}
    ).fillna("unknown")
    ads["publication_year"] = pd.to_datetime(ads.published_at, format="mixed", utc=True).dt.year
    fields = [
        "vacancy_id", "published_at", "publication_year", "region",
        "avg_monthly_wage_kzt", "experience_id", "education_signal",
        "english_signal", "advertised_pay_kzt",
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    ads[fields].to_csv(OUTPUT / "model_input.csv", index=False)

    regional = ads.groupby("region")["advertised_pay_kzt"]
    summary = regional.agg(listings="size", median_kzt="median")
    summary["q1_kzt"] = regional.quantile(0.25)
    summary["q3_kzt"] = regional.quantile(0.75)
    summary = summary.join(ads.groupby("region").avg_monthly_wage_kzt.first())
    summary = summary.sort_values("median_kzt", ascending=False)
    summary.to_csv(OUTPUT / "regional_pay_summary.csv")

    pay = ads.advertised_pay_kzt
    metric = FuncFormatter(lambda x, _: f"{x:,.0f}")
    fig, ax = plt.subplots(figsize=(8.4, 4.4), layout="constrained")
    ax.hist(pay, bins=np.geomspace(pay.min() * 0.999, pay.max() * 1.001, 26),
            color="#137D80", edgecolor="white")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(metric)
    ax.set(title=f"Distribution of advertised pay (n = {len(pay):,})",
           xlabel="Advertised amount (KZT, log scale)", ylabel="Listings")
    ax.grid(axis="y", alpha=.2)
    fig.savefig(OUTPUT / "pay_histogram.png", dpi=165)
    plt.close(fig)

    displayed = summary.loc[summary.listings.ge(15)].sort_values("median_kzt")
    groups = [regional.get_group(region) for region in displayed.index]
    fig, ax = plt.subplots(figsize=(8.4, 5.2), layout="constrained")
    ax.boxplot(groups, vert=False, patch_artist=True,
               boxprops={"facecolor": "#9CD5D0", "edgecolor": "#137D80"},
               medianprops={"color": "#14334B", "linewidth": 1.9},
               flierprops={"marker": ".", "markersize": 3, "alpha": .5})
    ax.set_yticks(range(1, len(groups) + 1),
                  [f"{region}  (n={n})" for region, n in displayed.listings.items()])
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(metric)
    ax.set(title="Advertised pay by region", xlabel="Advertised amount (KZT, log scale)")
    ax.grid(axis="x", alpha=.2)
    fig.savefig(OUTPUT / "regional_pay_boxplot.png", dpi=165)
    plt.close(fig)
    print(f"Eligible: {len(ads)}. Median: {pay.median():,.0f}. Quartiles: {pay.quantile(.25):,.0f}, {pay.quantile(.75):,.0f}.")
    print(summary.to_string())


if __name__ == "__main__":
    main()
