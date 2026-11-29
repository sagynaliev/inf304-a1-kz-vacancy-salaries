"""Join hh.kz pilot vacancies to a fixed official wage reference period."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
DATA = DATA_ROOT / "regional"
COLLECTOR_PILOT = DATA_ROOT / "processed" / "vacancies.csv"
REQUIRED = {"vacancy_id", "area_id", "salary_from", "salary_to"}


def integrate(vacancies, areas, wages, *, allow_unqualified_cities=False):
    missing = REQUIRED - set(vacancies.columns)
    if missing:
        raise ValueError(f"Missing pilot columns: {', '.join(sorted(missing))}")
    if vacancies.empty or vacancies.vacancy_id.isna().any() or not vacancies.vacancy_id.is_unique:
        raise ValueError("Pilot must contain at least one row and unique, nonblank vacancy IDs")

    merged = vacancies.merge(
        areas[["area_id", "region"]], on="area_id", how="left", validate="many_to_one"
    )
    if "city" in merged:
        # RSS omits area IDs. Use names that identify a single region.
        city_regions = areas[["city", "region"]].dropna().copy()
        city_regions["city"] = city_regions.city.str.strip().str.casefold()
        if allow_unqualified_cities:
            short_names = city_regions.assign(
                city=city_regions.city.str.replace(r"\s+\([^()]*\)$", "", regex=True)
            )
            short_names = short_names.loc[~short_names.city.isin(city_regions.city)]
            city_regions = pd.concat([city_regions, short_names], ignore_index=True)
        city_regions = city_regions.drop_duplicates().drop_duplicates("city", keep=False)
        needs_city = merged.area_id.isna()
        city_keys = merged.loc[needs_city, "city"].str.strip().str.casefold()
        merged.loc[needs_city, "region"] = city_keys.map(city_regions.set_index("city").region)

    merged = merged.merge(wages, on="region", how="left", validate="many_to_one")
    original_ids = vacancies.vacancy_id.reset_index(drop=True)
    if not merged.vacancy_id.equals(original_ids):
        raise ValueError("Regional joins changed the vacancy IDs or their order")
    if merged.loc[merged.region.notna(), "avg_monthly_wage_kzt"].isna().any():
        raise ValueError("An hh.kz region lacks an official wage")
    amounts = merged[["salary_from", "salary_to"]].apply(pd.to_numeric, errors="raise")
    merged["salary_disclosed"] = amounts.notna().any(axis=1)
    return merged


def summarize(merged):
    summary = (
        merged.dropna(subset=["region"])
        .groupby("region", as_index=False)
        .agg(vacancies=("vacancy_id", "size"), disclosed=("salary_disclosed", "sum"))
    )
    summary["disclosure_share"] = summary.disclosed / summary.vacancies
    return summary.sort_values(["disclosure_share", "region"], ascending=[False, True])


def plot(summary, destination):
    fig, ax = plt.subplots(figsize=(9, max(3.5, 1.8 + 0.36 * len(summary))))
    percentages = summary.disclosure_share * 100
    bars = ax.barh(summary.region, percentages, color="#167681")
    ax.bar_label(
        bars,
        labels=[f"{pct:.1f}% ({yes}/{total})" for pct, yes, total in
                zip(percentages, summary.disclosed, summary.vacancies)],
        padding=5,
        fontsize=9,
    )
    ax.set_xlim(0, 125)
    ax.set_xticks(range(0, 101, 20), [f"{x}%" for x in range(0, 101, 20)])
    ax.invert_yaxis()
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e0e7e9")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="both", length=0)
    ax.set_title("Vacancies that disclose pay by region", loc="left", fontweight="bold", pad=14)
    ax.set_xlabel("Share of mapped pilot vacancies")
    fig.tight_layout()
    fig.savefig(destination, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=COLLECTOR_PILOT)
    parser.add_argument("--output", type=Path, default=Path("reports/regional"))
    args = parser.parse_args()

    ids = {"vacancy_id": "string", "area_id": "string"}
    vacancies = pd.read_csv(args.pilot, dtype=ids)
    areas = pd.read_csv(DATA / "hh_city_regions.csv", dtype=ids)
    wages = pd.read_csv(DATA / "regional_wages.csv")
    merged = integrate(vacancies, areas, wages)
    summary = summarize(merged)
    args.output.mkdir(parents=True, exist_ok=True)
    merged.to_csv(args.output / "vacancies_with_regional_wages.csv", index=False)
    summary.to_csv(args.output / "salary_disclosure_by_region.csv", index=False)
    if not summary.empty:
        plot(summary, args.output / "salary_disclosure_by_region.png")
    else:
        (args.output / "salary_disclosure_by_region.png").unlink(missing_ok=True)
    location_columns = ["area_id"] + (["city"] if "city" in merged else [])
    unmatched = merged.loc[merged.region.isna(), location_columns]
    print(f"{len(merged)} vacancies; {len(summary)} regions; {len(unmatched)} unmatched")
    if not unmatched.empty:
        print("Unmatched locations:", unmatched.drop_duplicates().fillna("(blank)").to_dict("records"))


if __name__ == "__main__":
    main()
