"""Salary-disclosure and publication-date analysis with two simple figures."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .vacancy_quality import numeric_salary_mask

TEAL = "#137D80"
NAVY = "#14334B"
GREY = "#C9D6D8"
AMBER = "#C9852B"


def parse_dates(df: pd.DataFrame) -> pd.Series:
    """Parse publication timestamps as UTC; invalid values become NaT."""
    return pd.to_datetime(df["published_at"], format="mixed", utc=True, errors="coerce")


def salary_visibility(df: pd.DataFrame) -> pd.DataFrame:
    """Count vacancies with and without at least one numeric salary amount."""
    disclosed = numeric_salary_mask(df)
    total = len(df)
    specified = int(disclosed.sum())
    missing = total - specified
    table = pd.DataFrame({
        "category": ["Salary specified", "No salary specified"],
        "vacancies": [specified, missing],
    })
    table["share"] = table.vacancies / total if total else 0.0
    return table


def publication_by_year(df: pd.DataFrame) -> pd.DataFrame:
    """Count vacancies by publication year."""
    dates = parse_dates(df)
    counts = dates.dt.year.value_counts().sort_index()
    table = counts.rename_axis("year").reset_index(name="vacancies")
    table["year"] = table.year.astype(int)
    return table


def publication_by_month(df: pd.DataFrame) -> pd.DataFrame:
    """Count vacancies by publication month, including empty months."""
    dates = parse_dates(df)
    valid = dates.dropna()
    if valid.empty:
        return pd.DataFrame(columns=["month", "vacancies"])
    months = valid.dt.tz_convert("UTC").dt.tz_localize(None).dt.to_period("M")
    counts = months.value_counts().sort_index()
    full_range = pd.period_range(counts.index.min(), counts.index.max(), freq="M")
    counts = counts.reindex(full_range, fill_value=0)
    return pd.DataFrame({
        "month": [str(period) for period in counts.index],
        "vacancies": counts.to_numpy(dtype=int),
    })


def publication_by_month_2026(df: pd.DataFrame) -> pd.DataFrame:
    """Count 2026 publications for every month present in the archive.

    December is omitted because the archive was collected on 20 November 2026.
    """
    dates = parse_dates(df)
    months = dates.dt.tz_convert("UTC").dt.tz_localize(None).dt.month
    in_2026 = dates.dt.year.eq(2026)
    counts = months.loc[in_2026].value_counts().sort_index()
    if counts.empty:
        return pd.DataFrame(columns=["month", "month_label", "vacancies"])
    counts = counts.reindex(range(1, 12), fill_value=0)
    return pd.DataFrame({
        "month": [f"2026-{month:02d}" for month in counts.index],
        "month_label": [pd.Timestamp(2026, month, 1).strftime("%b") for month in counts.index],
        "vacancies": counts.to_numpy(dtype=int),
    })


def plot_salary_visibility(summary: pd.DataFrame, destination: str | Path) -> None:
    """Bar chart: share of vacancies with and without a numeric salary."""
    total = int(summary.vacancies.sum())
    shares = summary.share * 100
    fig, ax = plt.subplots(figsize=(7.6, 4.4), layout="constrained")
    bars = ax.bar(
        summary.category,
        shares,
        color=[TEAL, GREY],
        width=0.56,
        edgecolor="white",
    )
    labels = [
        f"{share:.1f}%\n({count:,} vacancies)"
        for share, count in zip(shares, summary.vacancies)
    ]
    ax.bar_label(bars, labels=labels, padding=6, fontsize=10, color=NAVY)
    ax.set_ylim(0, 108)
    ax.set_yticks(range(0, 101, 20), [f"{value}%" for value in range(0, 101, 20)])
    ax.set_xlabel("Salary field in the advertisement")
    ax.set_ylabel("Share of cleaned vacancies (%)")
    ax.set_title(
        f"Salary disclosure in cleaned rabota.kz vacancies (n = {total:,})",
        loc="left",
        fontweight="bold",
        pad=14,
    )
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#E4ECEC")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="both", length=0)
    fig.text(
        0.01,
        -0.04,
        "A numeric lower or upper bound in any currency counts as disclosed. "
        "Source: cleaned rabota.kz archive.",
        fontsize=8,
        color=NAVY,
    )
    fig.savefig(destination, dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_publication_trend(monthly: pd.DataFrame, destination: str | Path) -> None:
    """Line chart: monthly number of published vacancies in 2026."""
    if monthly.empty:
        raise ValueError("No 2026 publication dates to plot")
    x = list(range(len(monthly)))
    y = monthly.vacancies.to_numpy(dtype=int)
    fig, ax = plt.subplots(figsize=(8.4, 4.6), layout="constrained")
    ax.plot(
        x,
        y,
        color=TEAL,
        linewidth=2.2,
        marker="o",
        markersize=5,
        markerfacecolor="white",
        markeredgewidth=1.8,
        label="Published vacancies",
    )
    for position, value in zip(x, y):
        ax.annotate(
            f"{value}",
            (position, value),
            textcoords="offset points",
            xytext=(0, 9),
            ha="center",
            fontsize=9,
            color=NAVY,
        )
    ax.set_xticks(x, monthly.month_label)
    ax.set_ylim(0, max(y) * 1.24)
    ax.set_xlabel("Publication month (2026)")
    ax.set_ylabel("Published vacancies per month")
    ax.set_title(
        "Monthly number of published vacancies in the archive (2026)",
        loc="left",
        fontweight="bold",
        pad=14,
    )
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#E4ECEC")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="both", length=0)
    ax.legend(frameon=False, loc="upper right")
    ax.annotate(
        "November is incomplete\n(archive collected 20 Nov 2026)",
        (x[-1], y[-1]),
        textcoords="offset points",
        xytext=(-72, -52),
        ha="right",
        fontsize=8,
        color=AMBER,
        arrowprops={"arrowstyle": "-", "color": AMBER, "linewidth": 1},
    )
    fig.text(
        0.01,
        -0.05,
        f"2026 accounts for {int(y.sum()):,} of 1,076 cleaned ads. "
        "The archive is a sitemap snapshot with expired listings, not a market time series.",
        fontsize=8,
        color=NAVY,
    )
    fig.savefig(destination, dpi=180, bbox_inches="tight")
    plt.close(fig)


def analysis_tables(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Return the tables used by the report and the CSV outputs."""
    return {
        "salary_visibility": salary_visibility(df),
        "publication_by_year": publication_by_year(df),
        "publication_by_month": publication_by_month(df),
        "publication_2026": publication_by_month_2026(df),
    }
