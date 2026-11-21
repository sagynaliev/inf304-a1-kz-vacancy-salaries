from __future__ import annotations

import pytest

from collect_vacancies import extract_vacancy, merge_vacancy
from conftest import load_fixture, make_detail, make_item


COLLECTED_AT = "2026-11-18T12:00:00+00:00"


def test_extract_vacancy_full_payload():
    detail = load_fixture("vacancy_detail.json")

    row = extract_vacancy(detail, "python", COLLECTED_AT)

    assert row["vacancy_id"] == "139601482"
    assert row["source"] == "hh_api"
    assert row["title"] == "Senior Data Scientist"
    assert row["employer"] == "Тестовая компания"
    assert row["city"] == "Алматы"
    assert row["area_id"] == "160"
    assert row["salary_from"] == 900000
    assert row["salary_to"] == 1300000
    assert row["currency"] == "KZT"
    assert row["salary_gross"] is True
    assert row["experience"] == "От 3 до 6 лет"
    assert row["experience_id"] == "between3And6"
    assert row["employment"] == "Полная занятость"
    assert row["schedule"] == "Полный день"
    assert row["work_format"] == "Удалённо"
    assert row["professional_roles"] == "Аналитик данных"
    assert row["key_skills"] == "Python; SQL"
    assert row["published_at"] == "2026-11-18T09:00:00+0300"
    assert row["created_at"] == "2026-11-18T08:55:00+0300"
    assert "Английский язык" in row["description"]
    assert row["description_snippet"] is None
    assert row["salary_text"] is None
    assert row["url"] == "https://hh.kz/vacancy/139601482"
    assert row["source_query"] == "python"
    assert row["collected_at"] == COLLECTED_AT


def test_extract_missing_salary_keeps_nulls():
    detail = make_detail("1", salary=None)

    row = extract_vacancy(detail, "python", COLLECTED_AT)

    assert row["salary_from"] is None
    assert row["salary_to"] is None
    assert row["currency"] is None
    assert row["salary_gross"] is None


def test_extract_partial_salary_and_gross_false():
    detail = make_detail(
        "2",
        salary={"from": 300000, "to": None, "currency": "KZT", "gross": False},
    )

    row = extract_vacancy(detail, "python", COLLECTED_AT)

    assert row["salary_from"] == 300000
    assert row["salary_to"] is None
    assert row["salary_gross"] is False


def test_extract_missing_optional_fields():
    detail = make_detail("3", salary=None)
    detail.pop("area")
    detail.pop("employer")
    detail.pop("experience")
    detail.pop("employment")
    detail.pop("schedule")
    detail.pop("work_format")
    detail.pop("professional_roles")
    detail.pop("key_skills")
    detail.pop("published_at")
    detail.pop("created_at")
    detail["description"] = None
    detail["alternate_url"] = None
    detail["url"] = None

    row = extract_vacancy(detail, "python", COLLECTED_AT)

    assert row["city"] is None
    assert row["area_id"] is None
    assert row["employer"] is None
    assert row["experience"] is None
    assert row["employment"] is None
    assert row["schedule"] is None
    assert row["work_format"] == ""
    assert row["professional_roles"] == ""
    assert row["key_skills"] == ""
    assert row["published_at"] is None
    assert row["created_at"] is None
    assert row["description"] is None
    assert row["url"] is None


def test_extract_requires_vacancy_id():
    detail = make_detail("1")
    detail.pop("id")

    with pytest.raises(ValueError):
        extract_vacancy(detail, "python", COLLECTED_AT)


def test_extract_keeps_html_description_verbatim():
    description = "<p>Строка 1</p>\r\n<p>English B2 &amp; SQL</p>"
    detail = make_detail("4", description=description)

    row = extract_vacancy(detail, "python", COLLECTED_AT)

    assert row["description"] == description


def test_merge_search_item_and_detail_prefers_detail_values():
    item = make_item("5", name="Search title", salary=None)
    detail = make_detail("5", salary={"from": 1, "to": 2, "currency": "KZT", "gross": True})
    detail["name"] = "Detail title"

    merged = merge_vacancy(item, detail)

    assert merged["name"] == "Detail title"
    assert merged["salary"]["from"] == 1
    assert merged["area"]["name"] == "Алматы"


def test_merge_keeps_search_value_when_detail_field_is_missing():
    item = make_item("6", salary={"from": 700000, "to": None, "currency": "KZT", "gross": None})
    detail = make_detail("6")
    detail["salary"] = None

    merged = merge_vacancy(item, detail)

    assert merged["salary"]["from"] == 700000
