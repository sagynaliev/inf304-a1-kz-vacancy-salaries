from __future__ import annotations

import json
from pathlib import Path

import pytest

from hh_api import HHApiError, HHAuthError
from hh_rss import (
    collect_rss_vacancies,
    extract_rss_vacancy,
    parse_rss_page,
    parse_salary,
)
from storage import load_collected_ids, load_rows, save_rows

FIXED_NOW = "2026-11-18T12:00:00+00:00"
EMPTY_RSS = (
    "<?xml version='1.0' encoding='utf-8'?>"
    "<rss version=\"2.0\"><channel><title>HeadHunter Vacancy</title></channel></rss>"
)


def fixed_now() -> str:
    return FIXED_NOW


def rss_fixture_text() -> str:
    path = Path(__file__).parent / "fixtures" / "rss_page.xml"
    return path.read_text(encoding="utf-8")


def rss_item(
    vacancy_id: str,
    title: str = "Vacancy",
    salary: str = "не указан",
    city: str = "Алматы",
    employer: str = "Test Company",
) -> str:
    return (
        "<item>"
        "<pubDate>2026-11-18T10:00:00.000+03:00</pubDate>"
        "<title>{title}</title>"
        "<link>https://hh.kz/vacancy/{vid}</link>"
        '<guid isPermaLink="true">https://hh.kz/vacancy/{vid}</guid>'
        "<description><![CDATA["
        "<p>Вакансия компании: {employer}</p> "
        "<p>Создана: 18.11.2026</p> "
        "<p>Регион: {city}</p> "
        "<p>Предполагаемый уровень месячного дохода: {salary}</p>"
        "]]></description>"
        "</item>"
    ).format(
        vid=vacancy_id,
        title=title,
        salary=salary,
        city=city,
        employer=employer,
    )


def rss_xml(items) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>"
        '<rss version="2.0"><channel><title>HeadHunter Vacancy</title>'
        + "".join(items)
        + "</channel></rss>"
    )


class FakeRSSClient:
    base_url = "https://hh.kz"

    def __init__(self, pages, errors=None):
        self.pages = pages
        self.errors = errors or {}
        self.calls = []

    def get_text(self, path, params=None):
        assert params is not None
        query = str(params["text"])
        self.calls.append((path, query, dict(params)))
        error = self.errors.get(query)
        if error is not None:
            raise error
        return self.pages.get(query, EMPTY_RSS)


def run_rss(client, tmp_path, **kwargs):
    options = {
        "limit": 50,
        "queries": ["python"],
        "area": 40,
        "data_dir": tmp_path / "data",
        "now": fixed_now,
    }
    options.update(kwargs)
    return collect_rss_vacancies(client, **options)


def csv_path(tmp_path):
    return tmp_path / "data" / "processed" / "vacancies.csv"


@pytest.mark.parametrize(
    "text, expected_from, expected_to, expected_currency",
    [
        ("не указан", None, None, None),
        ("по договорённости", None, None, None),
        ("от 280 000 до 350 000 ₸", 280000, 350000, "KZT"),
        ("от\u00a0280\u00a0000\u00a0до\u00a0350\u00a0000\u00a0₸", 280000, 350000, "KZT"),
        ("до 600 000 ₸", None, 600000, "KZT"),
        ("от 450 000 ₸", 450000, None, "KZT"),
        ("500 000 - 800 000 KZT", 500000, 800000, "KZT"),
        ("1 000 USD", 1000, 1000, "USD"),
        ("от 1 200 000 до 1 500 000 тенге", 1200000, 1500000, "KZT"),
        ("300 000 руб.", 300000, 300000, "RUR"),
        ("2 500 €", 2500, 2500, "EUR"),
        ("1.000.000 KZT", 1000000, 1000000, "KZT"),
    ],
)
def test_parse_salary(text, expected_from, expected_to, expected_currency):
    parsed = parse_salary(text)

    assert parsed["from"] == expected_from
    assert parsed["to"] == expected_to
    assert parsed["currency"] == expected_currency
    assert parsed["text"] == text


def test_parse_rss_page_reads_all_items():
    items = parse_rss_page(rss_fixture_text())

    assert len(items) == 4
    assert items[0]["title"] == "Бухгалтер по поступлению"
    assert items[0]["link"] == "https://hh.kz/vacancy/139602282"
    assert "Вакансия компании: Сей-Нар" in items[0]["description"]


def test_extract_rss_vacancy_maps_available_fields():
    item = parse_rss_page(rss_fixture_text())[0]

    row = extract_rss_vacancy(item, "бухгалтер", FIXED_NOW)

    assert row["vacancy_id"] == "139602282"
    assert row["source"] == "hh_rss"
    assert row["title"] == "Бухгалтер по поступлению"
    assert row["employer"] == "Сей-Нар"
    assert row["city"] == "Усть-Каменогорск"
    assert row["salary_from"] == 280000
    assert row["salary_to"] == 350000
    assert row["currency"] == "KZT"
    assert row["salary_gross"] is None
    assert row["salary_text"] == "от 280 000 до 350 000 ₸"
    assert row["experience"] is None
    assert row["description"] is None
    assert "Вакансия компании" in row["description_snippet"]
    assert row["published_at"] == "2026-11-18T10:15:15.497+03:00"
    assert row["created_at"] == "2026-11-18"
    assert row["url"] == "https://hh.kz/vacancy/139602282"
    assert row["source_query"] == "бухгалтер"
    assert row["collected_at"] == FIXED_NOW


def test_extract_rss_missing_salary_and_entity_decoding():
    items = parse_rss_page(rss_fixture_text())

    row = extract_rss_vacancy(items[1], "python", FIXED_NOW)

    assert row["salary_from"] is None
    assert row["salary_to"] is None
    assert row["currency"] is None
    assert row["salary_text"] == "не указан"
    assert row["employer"] == "IT & Data"


def test_extract_rss_single_salary_value():
    item = parse_rss_page(rss_fixture_text())[3]

    row = extract_rss_vacancy(item, "переводчик", FIXED_NOW)

    assert row["salary_from"] == 1000
    assert row["salary_to"] == 1000
    assert row["currency"] == "USD"


def test_extract_rss_requires_id():
    item = {"title": "No link", "description": ""}

    with pytest.raises(ValueError):
        extract_rss_vacancy(item, "python", FIXED_NOW)


def test_parse_rss_invalid_xml_raises():
    with pytest.raises(HHApiError):
        parse_rss_page("<rss><channel>")


def test_rss_collects_limit_across_queries(tmp_path):
    pages = {
        "python": rss_xml(
            [
                rss_item("1", title="Python 1", salary="от 500 000 ₸"),
                rss_item("2", title="Python 2", salary="не указан"),
                rss_item("3", title="Python 3"),
            ]
        ),
        "бухгалтер": rss_xml(
            [
                rss_item("2", title="Python 2"),
                rss_item("4", title="Бухгалтер", salary="до 600 000 ₸"),
            ]
        ),
    }
    client = FakeRSSClient(pages)

    stats = run_rss(client, tmp_path, limit=3, queries=["python", "бухгалтер"])

    assert stats["total"] == 3
    assert stats["unique_ids"] == 3
    assert stats["collected_this_run"] == 3
    assert stats["with_salary"] == 2
    assert stats["without_salary"] == 1
    assert stats["with_description"] == 0
    assert stats["with_description_snippet"] == 3
    assert stats["data_source_counts"] == {"hh_rss": 3}
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "2", "4"}
    assert [call[1] for call in client.calls] == ["python", "бухгалтер"]
    assert client.calls[0][2]["search_field"] == "name"


def test_rss_saves_raw_xml_and_metadata(tmp_path):
    client = FakeRSSClient({"python": rss_xml([rss_item("1")])})

    run_rss(client, tmp_path, limit=1)

    data_dir = tmp_path / "data"
    assert (data_dir / "raw" / "rss" / "query_01.xml").exists()
    meta_path = data_dir / "raw" / "rss" / "queries.json"
    with open(meta_path, "r", encoding="utf-8") as handle:
        meta = json.load(handle)
    assert meta["source"] == "hh_rss"
    assert meta["area"] == 40
    assert meta["queries"] == ["python"]
    assert meta["per_page"] == 20
    assert meta["max_pages"] == 1


def test_rss_resume_skips_existing_ids(tmp_path):
    pages = {
        "python": rss_xml(
            [
                rss_item("1", title="One"),
                rss_item("2", title="Two"),
                rss_item("3", title="Three"),
            ]
        )
    }

    first = run_rss(FakeRSSClient(pages), tmp_path, limit=2)
    assert first["total"] == 2

    second = run_rss(FakeRSSClient(pages), tmp_path, limit=3)

    assert second["total"] == 3
    assert second["collected_this_run"] == 1
    rows = load_rows(csv_path(tmp_path))
    assert [row["vacancy_id"] for row in rows] == ["1", "2", "3"]


def test_rss_parse_error_continues_next_query(tmp_path):
    pages = {
        "bad": "<rss><channel>",
        "good": rss_xml([rss_item("1")]),
    }
    client = FakeRSSClient(pages)

    stats = run_rss(client, tmp_path, limit=1, queries=["bad", "good"])

    assert stats["total"] == 1
    assert stats["error_count"] == 1
    assert stats["errors"][0]["stage"] == "rss"
    assert [call[1] for call in client.calls] == ["bad", "good"]


def test_rss_auth_error_propagates_and_saves_stats(tmp_path):
    client = FakeRSSClient({}, errors={"python": HHAuthError("blocked")})

    with pytest.raises(HHAuthError):
        run_rss(client, tmp_path, limit=5)

    stats_path = tmp_path / "data" / "processed" / "collection_stats.json"
    with open(stats_path, "r", encoding="utf-8") as handle:
        stats = json.load(handle)
    assert stats["total"] == 0
    assert stats["error_count"] == 1


def test_rss_target_already_reached_makes_no_calls(tmp_path):
    data_dir = tmp_path / "data"
    (data_dir / "processed").mkdir(parents=True)
    save_rows(
        data_dir / "processed" / "vacancies.csv",
        [{"vacancy_id": "1"}, {"vacancy_id": "2"}],
    )
    client = FakeRSSClient({})

    stats = run_rss(client, tmp_path, limit=2)

    assert stats["total"] == 2
    assert stats["collected_this_run"] == 0
    assert client.calls == []


def test_rss_missing_salary_is_empty_in_csv(tmp_path):
    pages = {
        "python": rss_xml(
            [
                rss_item("1", salary="не указан"),
                rss_item("2", salary="от 500 000 ₸"),
            ]
        )
    }

    stats = run_rss(FakeRSSClient(pages), tmp_path, limit=2)

    rows = {row["vacancy_id"]: row for row in load_rows(csv_path(tmp_path))}
    assert rows["1"]["salary_from"] == ""
    assert rows["1"]["salary_text"] == "не указан"
    assert rows["1"]["source"] == "hh_rss"
    assert rows["1"]["description"] == ""
    assert rows["2"]["salary_from"] == "500000"
    assert rows["2"]["currency"] == "KZT"
    assert stats["with_salary"] == 1


def test_rss_atomic_and_query_quota_is_balanced(tmp_path):
    pages = {
        "a": rss_xml([rss_item("101"), rss_item("102"), rss_item("103")]),
        "b": rss_xml([rss_item("201"), rss_item("202"), rss_item("203")]),
    }

    stats = run_rss(FakeRSSClient(pages), tmp_path, limit=4, queries=["a", "b"])

    rows = load_rows(csv_path(tmp_path))
    assert stats["total"] == 4
    assert [row["source_query"] for row in rows] == ["a", "a", "b", "b"]
