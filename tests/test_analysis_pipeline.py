from pathlib import Path

from scripts.analysis.analyze_vacancies import build_quality_outputs
from src.vacancy_quality import load_clean_vacancies


def test_analysis_pipeline_writes_all_report_artifacts(tmp_path):
    frame = load_clean_vacancies("reports/preparation/rabota_kz_clean_with_wages.csv")
    summary = build_quality_outputs(frame, tmp_path)
    expected = {
        "analysis_summary.json",
        "quality_checks.csv",
        "missing_values.csv",
        "currency_breakdown.csv",
        "salary_visibility.csv",
        "salary_visibility.png",
        "publication_dates_by_year.csv",
        "publication_dates_by_month.csv",
        "publication_dates_2026.csv",
        "publication_trend.png",
        "vacancy_quality_flags.csv",
        "pay_period_cues.csv",
    }
    assert expected <= {path.name for path in tmp_path.iterdir()}
    assert summary["rows"]["total"] == 1076
    assert summary["salary"]["disclosed"] == 959
    assert (tmp_path / "salary_visibility.png").stat().st_size > 1000
    assert (tmp_path / "publication_trend.png").stat().st_size > 1000
    flags = Path(tmp_path / "vacancy_quality_flags.csv").read_text(encoding="utf-8")
    assert flags.count("\n") == 1077
