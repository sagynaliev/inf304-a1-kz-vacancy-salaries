import pandas as pd
import pytest

from src.vacancy_quality import (
    add_quality_flags,
    currency_summary,
    duplicate_rows,
    infer_pay_period,
    load_clean_vacancies,
    missing_summary,
    numeric_salary_mask,
    summarize_quality,
)


def make_frame(**overrides):
    base = {
        "vacancy_id": ["v1", "v2", "v3"],
        "source": ["rabota_kz"] * 3,
        "title": ["Role 1", "Role 2", "Role 3"],
        "city": ["Алматы", "Астана", "Актау"],
        "url": ["https://rabota.kz/job/1", "https://rabota.kz/job/2", "https://rabota.kz/job/3"],
        "salary_from": [100000.0, None, 500.0],
        "salary_to": [200000.0, None, 800.0],
        "currency": ["KZT", None, "USD"],
        "salary_text": [None, None, None],
        "salary_disclosed": [True, False, True],
        "published_at": [
            "2026-01-10T10:00:00Z",
            "2026-02-10T10:00:00Z",
            "2026-03-10T10:00:00Z",
        ],
        "description": [
            "Salary 150 000 KZT per month. Higher education required.",
            "No salary mentioned. English is not required.",
            "",
        ],
        "education_level": ["высшее", None, None],
        "english_mentioned": [None, False, None],
        "region": ["Almaty city", "Astana city", None],
        "active_at_fetch": [True, False, True],
    }
    base.update(overrides)
    return pd.DataFrame(base)


def test_numeric_salary_mask_accepts_either_bound_and_ignores_invalid_values():
    frame = make_frame(
        salary_from=[100.0, None, 0.0],
        salary_to=[None, 200.0, -5.0],
    )
    assert numeric_salary_mask(frame).tolist() == [True, True, False]


def test_duplicate_rows_uses_source_and_vacancy_id():
    frame = make_frame()
    frame = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    assert duplicate_rows(frame) == 1


def test_missing_summary_counts_blank_strings_and_missing_values():
    frame = make_frame()
    frame.loc[0, "title"] = "   "
    table = missing_summary(frame, ["title", "salary_to"]).set_index("field")
    assert table.loc["title", "missing"] == 1
    assert table.loc["salary_to", "missing"] == 1
    assert table.loc["title", "missing_share"] == pytest.approx(1 / 3)


def test_currency_summary_only_counts_disclosed_salaries():
    table = currency_summary(make_frame()).set_index("currency")
    assert table.loc["KZT", "vacancies"] == 1
    assert table.loc["USD", "vacancies"] == 1
    assert "(blank)" not in table.index


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Зарплата 500 000 тенге в месяц", "monthly"),
        ("Оплата 2 500 тг в час", "hourly"),
        ("Доход за смену 15 000 тенге", "shift"),
        ("Выплаты раз в неделю", "weekly"),
        ("Оплата в день 20 000 тенге", "daily"),
        ("300 000 в месяц, работа в день", "monthly"),
        ("We pay 20 USD per hour", "hourly"),
        ("Приглашаем на день рождения коллег", "unknown"),
        ("", "unknown"),
        (None, "unknown"),
    ],
)
def test_infer_pay_period_returns_a_cue_and_evidence(text, expected):
    period, evidence = infer_pay_period(text)
    assert period == expected
    assert (evidence is None) == (expected == "unknown")


def test_missing_education_and_english_are_unknown_not_false():
    flags = add_quality_flags(make_frame())
    assert flags.loc[2, "education_signal_known"] == False
    assert flags.loc[2, "english_signal_known"] == False
    # An explicit negative statement is a known signal, not a missing value.
    assert flags.loc[1, "english_signal_known"] == True


def test_quality_flags_keep_all_rows_and_expose_eligibility():
    frame = make_frame()
    flags = add_quality_flags(frame)
    assert len(flags) == len(frame)
    assert flags.salary_level_eligible.tolist() == [True, False, False]
    assert flags.date_valid.all()
    assert flags.description_present.tolist() == [True, True, False]


def test_summary_has_reconciled_counts():
    summary = summarize_quality(make_frame())
    assert summary["rows"]["total"] == 3
    assert summary["rows"]["duplicate_rows"] == 0
    assert summary["salary"]["disclosed"] == 2
    assert summary["salary"]["missing"] == 1
    assert summary["salary"]["kzt_disclosed"] == 1
    assert summary["salary"]["other_currency_disclosed"] == 1
    assert summary["salary"]["flag_mismatches"] == 0
    assert summary["requirements"]["education_known"] == 1
    assert summary["requirements"]["english_known"] == 1
    assert summary["requirements"]["english_unknown"] == 2


def test_real_clean_archive_matches_documented_totals():
    df = load_clean_vacancies("reports/preparation/rabota_kz_clean_with_wages.csv")
    summary = summarize_quality(df)
    assert summary["rows"]["total"] == 1076
    assert summary["rows"]["unique_identity"] == 1076
    assert summary["rows"]["duplicate_rows"] == 0
    assert summary["rows"]["missing_description"] == 0
    assert summary["rows"]["missing_published_at"] == 0
    assert summary["salary"]["disclosed"] == 959
    assert summary["salary"]["missing"] == 117
    assert summary["salary"]["kzt_disclosed"] == 918
    assert summary["salary"]["flag_mismatches"] == 0
    assert summary["currencies"]["counts"] == {"KZT": 918, "USD": 34, "EUR": 4, "RUB": 3}
    assert summary["dates"]["valid"] == 1076
    assert summary["dates"]["rows_2026"] == 1004
    assert summary["requirements"]["education_known"] == 122
    assert summary["requirements"]["english_known"] == 74
