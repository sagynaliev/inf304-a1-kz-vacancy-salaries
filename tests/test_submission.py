import re

import pandas as pd

from scripts.analysis.prepare_submission import minimized_table
from src.salary_analysis import publication_by_month


def test_minimized_main_table_preserves_rows_and_targets_without_free_text():
    source = pd.read_csv("reports/preparation/rabota_kz_clean_with_wages.csv", dtype={"vacancy_id": "string"})
    result = minimized_table(source)
    expected = pd.read_csv("reports/alikhans-analysis/model_input.csv", dtype={"vacancy_id": "string"})
    assert len(result) == 1076
    assert result.vacancy_id.is_unique
    assert not result.is_generated.any()
    assert not {"description", "title", "employer", "city", "url", "education_evidence", "english_evidence"} & set(result)
    assert not re.search(r"[\u0400-\u04ff]", result.to_csv(index=False))
    aligned = result.dropna(subset=["advertised_pay_kzt"]).merge(expected, on="vacancy_id", validate="one_to_one")
    assert len(aligned) == len(expected) == 918
    for col in ["advertised_pay_kzt", "education_signal", "english_signal", "experience_id"]:
        pd.testing.assert_series_equal(aligned[col + "_x"], aligned[col + "_y"], check_names=False)


def test_monthly_resample_uses_utc_boundaries_and_counts_empty_months():
    frame = pd.DataFrame({"published_at": ["2026-02-01T00:30:00+05:00", "2026-03-12T00:00:00Z", "bad"]})
    monthly = publication_by_month(frame)
    assert monthly.month.tolist() == ["2026-01", "2026-02", "2026-03"]
    assert monthly.vacancies.tolist() == [1, 0, 1]
