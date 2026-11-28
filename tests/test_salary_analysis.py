import pandas as pd
import pytest

from src.salary_analysis import (
    analysis_tables,
    plot_publication_trend,
    plot_salary_visibility,
    publication_by_month,
    publication_by_month_2026,
    publication_by_year,
    salary_visibility,
)


def make_dates_frame():
    return pd.DataFrame({
        "published_at": [
            "2026-01-05T10:00:00Z",
            "2026-01-20T10:00:00Z",
            "2026-03-01T10:00:00Z",
            "2025-12-31T10:00:00Z",
            "not-a-date",
        ],
        "salary_from": [100.0, None, 300.0, 400.0, None],
        "salary_to": [None, None, 500.0, 600.0, None],
    })


def test_salary_visibility_counts_both_bounds_and_share():
    table = salary_visibility(make_dates_frame()).set_index("category")
    assert table.loc["Salary specified", "vacancies"] == 3
    assert table.loc["No salary specified", "vacancies"] == 2
    assert table.loc["Salary specified", "share"] == pytest.approx(0.6)


def test_publication_by_year_ignores_invalid_dates():
    table = publication_by_year(make_dates_frame()).set_index("year")
    assert table.loc[2025, "vacancies"] == 1
    assert table.loc[2026, "vacancies"] == 3
    assert 2024 not in table.index


def test_publication_by_month_includes_empty_months():
    table = publication_by_month(make_dates_frame()).set_index("month")
    assert table.loc["2026-01", "vacancies"] == 2
    assert table.loc["2026-02", "vacancies"] == 0
    assert table.loc["2026-03", "vacancies"] == 1
    assert table.loc["2025-12", "vacancies"] == 1


def test_publication_2026_uses_month_labels_and_omits_december():
    table = publication_by_month_2026(make_dates_frame())
    assert table.month.tolist() == [f"2026-{month:02d}" for month in range(1, 12)]
    assert table.month_label.tolist() == [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov",
    ]
    assert table.vacancies.sum() == 3


def test_plots_are_written_to_files(tmp_path):
    frame = make_dates_frame()
    visibility = salary_visibility(frame)
    monthly = publication_by_month_2026(frame)
    visibility_path = tmp_path / "visibility.png"
    trend_path = tmp_path / "trend.png"
    plot_salary_visibility(visibility, visibility_path)
    plot_publication_trend(monthly, trend_path)
    assert visibility_path.stat().st_size > 1000
    assert trend_path.stat().st_size > 1000


def test_analysis_tables_returns_all_expected_keys():
    tables = analysis_tables(make_dates_frame())
    assert set(tables) == {
        "salary_visibility",
        "publication_by_year",
        "publication_by_month",
        "publication_2026",
    }


def test_plot_publication_trend_rejects_empty_input(tmp_path):
    with pytest.raises(ValueError):
        plot_publication_trend(
            pd.DataFrame(columns=["month", "month_label", "vacancies"]),
            tmp_path / "empty.png",
        )
