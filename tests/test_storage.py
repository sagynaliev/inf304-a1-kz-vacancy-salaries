from __future__ import annotations

import csv
import json

import pytest

from storage import (
    CSV_FIELDS,
    build_stats,
    ensure_data_dirs,
    load_collected_ids,
    load_rows,
    save_queries_meta,
    save_raw_search,
    save_raw_vacancy,
    save_rows,
    save_stats,
)


def make_row(vacancy_id="1", **overrides):
    row = {field: "" for field in CSV_FIELDS}
    row.update(
        {
            "vacancy_id": str(vacancy_id),
            "source": "hh_api",
            "title": "Разработчик Python",
            "employer": "Компания",
            "city": "Алматы",
            "area_id": "160",
            "salary_from": 500000,
            "salary_to": 700000,
            "currency": "KZT",
            "salary_gross": True,
            "experience": "От 1 до 3 лет",
            "experience_id": "between1And3",
            "employment": "Полная занятость",
            "schedule": "Полный день",
            "work_format": "Удалённо",
            "professional_roles": "Программист",
            "key_skills": "Python; SQL",
            "published_at": "2026-11-18T09:00:00+0300",
            "created_at": "2026-11-18T08:55:00+0300",
            "description": "<p>Описание</p>",
            "url": "https://hh.kz/vacancy/1",
            "source_query": "python",
            "collected_at": "2026-11-18T12:00:00+00:00",
        }
    )
    row.update(overrides)
    return row


def test_ensure_data_dirs_creates_structure(tmp_path):
    paths = ensure_data_dirs(tmp_path / "data")

    assert paths["raw"].is_dir()
    assert paths["search"].is_dir()
    assert paths["vacancies"].is_dir()
    assert paths["processed"].is_dir()
    assert paths["csv"].name == "vacancies.csv"
    assert paths["stats"].name == "collection_stats.json"


def test_save_and_load_csv_preserves_values(tmp_path):
    path = tmp_path / "vacancies.csv"
    description = "<p>Строка 1</p>\n<p>English B2, SQL &amp; Python</p>"
    row = make_row(description=description)

    save_rows(path, [row])
    loaded = load_rows(path)

    assert len(loaded) == 1
    assert loaded[0]["vacancy_id"] == "1"
    assert loaded[0]["title"] == "Разработчик Python"
    assert loaded[0]["description"] == description
    assert loaded[0]["salary_from"] == "500000"
    assert loaded[0]["salary_gross"] == "True"


def test_save_csv_writes_utf8_bom_for_excel(tmp_path):
    path = tmp_path / "vacancies.csv"

    save_rows(path, [make_row()])

    assert path.read_bytes().startswith(b"\xef\xbb\xbf")


def test_load_empty_csv_returns_empty_list(tmp_path):
    assert load_rows(tmp_path / "missing.csv") == []


def test_load_rows_deduplicates_by_vacancy_id(tmp_path):
    path = tmp_path / "vacancies.csv"
    save_rows(
        path,
        [
            make_row("1", title="First"),
            make_row("1", title="Duplicate"),
            make_row("2", title="Second"),
            make_row("", title="No ID"),
        ],
    )

    loaded = load_rows(path)

    assert [row["vacancy_id"] for row in loaded] == ["1", "2"]
    assert loaded[0]["title"] == "First"


def test_load_collected_ids(tmp_path):
    path = tmp_path / "vacancies.csv"
    save_rows(path, [make_row("10"), make_row("20")])

    assert load_collected_ids(path) == {"10", "20"}


def test_load_rows_rejects_old_schema(tmp_path):
    path = tmp_path / "vacancies.csv"
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["vacancy_id", "title"])
        writer.writerow(["1", "Test"])

    with pytest.raises(ValueError):
        load_rows(path)


def test_save_and_load_raw_search(tmp_path):
    payload = {"items": [{"id": "1"}], "pages": 1}
    search_dir = tmp_path / "search"

    path = save_raw_search(search_dir, 2, 3, payload)

    assert path == search_dir / "query_02_page_003.json"
    with open(path, "r", encoding="utf-8") as handle:
        assert json.load(handle) == payload


def test_save_raw_vacancy_is_immutable(tmp_path):
    vacancies_dir = tmp_path / "vacancies"
    first = {"id": "1", "description": "original"}
    second = {"id": "1", "description": "updated"}

    path = save_raw_vacancy(vacancies_dir, "1", first)
    save_raw_vacancy(vacancies_dir, "1", second)

    with open(path, "r", encoding="utf-8") as handle:
        saved = json.load(handle)
    assert saved["description"] == "original"


def test_save_raw_vacancy_sanitizes_id(tmp_path):
    path = save_raw_vacancy(tmp_path, "../evil/id", {"id": "1"})

    assert path.parent == tmp_path
    assert ".." not in path.name
    assert "/" not in path.name


def test_save_queries_meta(tmp_path):
    path = save_queries_meta(tmp_path, ["python", "аналитик"], 40, 100, 20)

    with open(path, "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    assert meta["area"] == 40
    assert meta["queries"] == ["python", "аналитик"]
    assert meta["per_page"] == 100
    assert meta["search_field"] == "name"


def test_save_stats(tmp_path):
    path = tmp_path / "stats.json"
    save_stats(path, {"total": 1})

    with open(path, "r", encoding="utf-8") as handle:
        assert json.load(handle) == {"total": 1}


def test_build_stats_counts_salary_city_and_description():
    rows = [
        make_row("1", city="Алматы"),
        make_row(
            "2",
            city="Астана",
            salary_from=None,
            salary_to=None,
            currency=None,
            salary_gross=None,
            description=None,
        ),
        make_row("3", city="Алматы", salary_from=None, salary_to=900000),
        make_row("4", city="", salary_from=0, salary_to=None),
    ]

    stats = build_stats(
        rows,
        target=10,
        errors=[{"stage": "detail", "vacancy_id": "9", "error": "gone"}],
        started_at="start",
        finished_at="finish",
        collected_this_run=4,
        context={"area": 40},
    )

    assert stats["total"] == 4
    assert stats["unique_ids"] == 4
    assert stats["with_salary"] == 3
    assert stats["without_salary"] == 1
    assert stats["with_description"] == 3
    assert stats["without_description"] == 1
    assert stats["city_count"] == 2
    assert stats["top_cities"][0] == {"city": "Алматы", "count": 2}
    assert stats["target"] == 10
    assert stats["target_reached"] is False
    assert stats["collected_this_run"] == 4
    assert stats["error_count"] == 1
    assert stats["area"] == 40
    assert stats["salary_gross_counts"]["true"] == 3
    assert stats["salary_gross_counts"]["unknown"] == 1


def test_build_stats_handles_reloaded_string_values():
    rows = [
        {
            "vacancy_id": "1",
            "salary_from": "500000",
            "salary_to": "",
            "city": "Алматы",
            "description": "text",
            "currency": "KZT",
            "salary_gross": "False",
            "experience": "Нет опыта",
            "source_query": "python",
        },
        {
            "vacancy_id": "2",
            "salary_from": "",
            "salary_to": "",
            "city": "",
            "description": "",
            "currency": "",
            "salary_gross": "",
            "experience": "",
            "source_query": "",
        },
    ]

    stats = build_stats(rows, 2, [], "start", "finish", 0)

    assert stats["with_salary"] == 1
    assert stats["city_count"] == 1
    assert stats["currencies"] == {"KZT": 1}
    assert stats["experience_counts"] == {"Нет опыта": 1}
    assert stats["source_counts"] == {"python": 1}
    assert stats["salary_gross_counts"]["false"] == 1
    assert stats["salary_gross_counts"]["unknown"] == 1


def test_build_stats_counts_boolean_false_values_in_memory():
    rows = [
        {
            "vacancy_id": "1",
            "salary_from": 100000,
            "salary_to": "",
            "salary_gross": False,
            "english_mentioned": False,
            "description": "text",
            "education_level": "высшее",
            "city": "Алматы",
        },
        {
            "vacancy_id": "2",
            "salary_from": 200000,
            "salary_to": "",
            "salary_gross": True,
            "english_mentioned": True,
            "description": "text",
            "education_level": "среднее",
            "city": "Астана",
        },
    ]

    stats = build_stats(rows, 2, [], "start", "finish", 2)

    assert stats["salary_gross_counts"]["false"] == 1
    assert stats["salary_gross_counts"]["true"] == 1
    assert stats["with_english_mentioned"] == 1
    assert stats["with_english_not_mentioned"] == 1
    assert stats["with_education"] == 2


def test_load_rows_keeps_same_id_from_different_sources(tmp_path):
    path = tmp_path / "vacancies.csv"
    save_rows(
        path,
        [
            make_row("1", source="hh_rss"),
            make_row("1", source="rabota_kz"),
            make_row("1", source="hh_rss"),
        ],
    )

    loaded = load_rows(path)

    assert {(row["source"], row["vacancy_id"]) for row in loaded} == {
        ("hh_rss", "1"),
        ("rabota_kz", "1"),
    }


def test_build_stats_counts_unique_source_id_keys():
    rows = [
        make_row("1", source="hh_rss"),
        make_row("1", source="rabota_kz"),
    ]

    stats = build_stats(rows, 2, [], "start", "finish", 2)

    assert stats["total"] == 2
    assert stats["unique_ids"] == 2
