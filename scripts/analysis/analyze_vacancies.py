"""Run Aibek's data-quality, salary-visibility and publication-date analysis."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.salary_analysis import (
    analysis_tables,
    plot_publication_trend,
    plot_salary_visibility,
)
from src.vacancy_quality import (
    DATE_FIELD,
    IDENTITY,
    add_quality_flags,
    flatten_summary,
    infer_pay_period,
    load_clean_vacancies,
    missing_summary,
    summarize_quality,
)

DEFAULT_INPUT = Path("reports/preparation/rabota_kz_clean_with_wages.csv")
DEFAULT_OUTPUT = Path("reports/aibek-analysis")
REQUIRED_COLUMNS = {
    *IDENTITY,
    "title",
    "city",
    "url",
    "description",
    "salary_from",
    "salary_to",
    "currency",
    "salary_text",
    "salary_disclosed",
    DATE_FIELD,
    "education_level",
    "english_mentioned",
    "region",
    "active_at_fetch",
}


def build_quality_outputs(df: pd.DataFrame, output: Path) -> dict:
    """Write tables and figures, then return the JSON summary."""
    missing_columns = REQUIRED_COLUMNS - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing_columns))}")

    output.mkdir(parents=True, exist_ok=True)
    flags = add_quality_flags(df)
    summary = summarize_quality(df)
    tables = analysis_tables(df)

    (output / "analysis_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    flatten_summary(summary).to_csv(output / "quality_checks.csv", index=False)
    missing_summary(
        df,
        [
            "salary_from", "salary_to", "currency", DATE_FIELD,
            "description", "title", "city", "url", "region",
            "education_level", "english_mentioned",
        ],
    ).to_csv(output / "missing_values.csv", index=False)

    currency = (
        df.loc[flags["has_salary_amount"], "currency"]
        .fillna("(blank)")
        .astype(str)
        .str.upper()
        .value_counts()
        .rename_axis("currency")
        .reset_index(name="vacancies")
    )
    currency["share_of_disclosed"] = currency.vacancies / int(flags["has_salary_amount"].sum())
    currency.to_csv(output / "currency_breakdown.csv", index=False)

    tables["salary_visibility"].to_csv(output / "salary_visibility.csv", index=False)
    tables["publication_by_year"].to_csv(output / "publication_dates_by_year.csv", index=False)
    tables["publication_by_month"].to_csv(output / "publication_dates_by_month.csv", index=False)
    tables["publication_2026"].to_csv(output / "publication_dates_2026.csv", index=False)
    flags.to_csv(output / "vacancy_quality_flags.csv", index=False)

    cues = flags.loc[flags["pay_period_known"], ["vacancy_id", "pay_period_cue"]].copy()
    cues["evidence"] = [
        infer_pay_period(text)[1]
        for text in df.loc[cues.index, "description"].tolist()
    ]
    cues.to_csv(output / "pay_period_cues.csv", index=False)

    plot_salary_visibility(tables["salary_visibility"], output / "salary_visibility.png")
    plot_publication_trend(tables["publication_2026"], output / "publication_trend.png")
    return summary


def print_summary(summary: dict) -> None:
    rows = summary["rows"]
    salary = summary["salary"]
    dates = summary["dates"]
    requirements = summary["requirements"]
    print(f"Rows: {rows['total']:,}; unique (source, vacancy_id): {rows['unique_identity']:,}")
    print(f"Duplicate rows: {rows['duplicate_rows']}; missing descriptions: {rows['missing_description']}")
    print(
        f"Salary disclosed: {salary['disclosed']:,} ({salary['disclosed_share']:.1%}); "
        f"missing: {salary['missing']:,} ({salary['missing_share']:.1%})"
    )
    print(
        f"KZT amounts: {salary['kzt_disclosed']:,}; other currencies: "
        f"{salary['other_currency_disclosed']:,}; flag mismatches: {salary['flag_mismatches']}"
    )
    print(
        f"Publication dates: {dates['valid']:,} valid; 2026: {dates['rows_2026']:,} "
        f"({dates['share_2026']:.1%}); range {dates['min'][:10]} to {dates['max'][:10]}"
    )
    print(
        f"Education signal known: {requirements['education_known']:,} "
        f"({requirements['education_known_share']:.1%}); English signal known: "
        f"{requirements['english_known']:,} ({requirements['english_known_share']:.1%})"
    )
    print("Unstated education or English requirements are treated as unknown, not as absence.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    df = load_clean_vacancies(args.input)
    summary = build_quality_outputs(df, args.output)
    print_summary(summary)
    print(f"Saved analysis to {args.output}")


if __name__ == "__main__":
    main()
