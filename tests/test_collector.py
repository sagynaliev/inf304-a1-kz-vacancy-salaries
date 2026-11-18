from __future__ import annotations

import json

import pytest

from collect_vacancies import collect_vacancies
from conftest import FakeHHClient, make_detail, make_item, make_page
from hh_api import HHApiError, HHAuthError, HHNotFoundError
from storage import load_collected_ids, load_rows, save_rows

FIXED_NOW = "2026-11-18T12:00:00+00:00"


def fixed_now() -> str:
    return FIXED_NOW


def run(client, tmp_path, **kwargs):
    options = {
        "limit": 50,
        "queries": ["python"],
        "per_page": 100,
        "max_pages": 20,
        "data_dir": tmp_path / "data",
        "now": fixed_now,
    }
    options.update(kwargs)
    return collect_vacancies(client, **options)


def csv_path(tmp_path):
    return tmp_path / "data" / "processed" / "vacancies.csv"


def test_pagination_collects_pages_until_limit(tmp_path):
    pages = {
        "python": [
            make_page([make_item("1"), make_item("2")], pages=3, found=6),
            make_page([make_item("3"), make_item("4")], pages=3, found=6),
            make_page([make_item("5"), make_item("6")], pages=3, found=6),
        ]
    }
    details = {str(i): make_detail(str(i)) for i in range(1, 7)}
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=5, per_page=2)

    assert stats["total"] == 5
    assert stats["unique_ids"] == 5
    assert stats["collected_this_run"] == 5
    assert stats["target_reached"] is True
    assert [call[1] for call in client.search_calls] == [0, 1, 2]
    assert client.detail_calls == ["1", "2", "3", "4", "5"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "2", "3", "4", "5"}


def test_pagination_saves_raw_responses(tmp_path):
    pages = {"python": [make_page([make_item("1")], pages=1)]}
    client = FakeHHClient(pages, {"1": make_detail("1")})

    run(client, tmp_path, limit=1)

    data_dir = tmp_path / "data"
    assert (data_dir / "raw" / "search" / "query_01_page_000.json").exists()
    assert (data_dir / "raw" / "search" / "queries.json").exists()
    assert (data_dir / "raw" / "vacancies" / "1.json").exists()
    assert (data_dir / "processed" / "collection_stats.json").exists()


def test_deduplicates_across_queries_and_existing_csv(tmp_path):
    data_dir = tmp_path / "data"
    (data_dir / "processed").mkdir(parents=True)
    save_rows(
        data_dir / "processed" / "vacancies.csv",
        [{"vacancy_id": "1", "title": "Already collected"}],
    )
    pages = {
        "python": [make_page([make_item("1"), make_item("2"), make_item("3")])],
        "аналитик": [make_page([make_item("2"), make_item("3"), make_item("4")])],
    }
    details = {str(i): make_detail(str(i)) for i in range(2, 5)}
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=3, queries=["python", "аналитик"])

    assert stats["total"] == 3
    assert stats["collected_this_run"] == 2
    assert client.detail_calls == ["2", "3"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "2", "3"}
    assert stats["source_counts"] == {"python": 1, "аналитик": 1}


def test_deduplicates_within_query_pages(tmp_path):
    pages = {
        "python": [
            make_page([make_item("1"), make_item("2")], pages=2),
            make_page([make_item("2"), make_item("3")], pages=2),
        ]
    }
    details = {str(i): make_detail(str(i)) for i in range(1, 4)}
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=3, per_page=2)

    assert stats["total"] == 3
    assert client.detail_calls == ["1", "2", "3"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "2", "3"}


def test_resume_continues_after_interruption(tmp_path):
    pages = {
        "python": [make_page([make_item(str(i)) for i in range(1, 5)], pages=1)]
    }
    details = {str(i): make_detail(str(i)) for i in range(1, 5)}

    first_client = FakeHHClient(pages, details)
    first_stats = run(first_client, tmp_path, limit=2)
    assert first_stats["total"] == 2
    assert first_client.detail_calls == ["1", "2"]

    second_client = FakeHHClient(pages, details)
    second_stats = run(second_client, tmp_path, limit=4)

    assert second_stats["total"] == 4
    assert second_stats["collected_this_run"] == 2
    assert second_client.detail_calls == ["3", "4"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "2", "3", "4"}


def test_detail_failure_is_recorded_and_does_not_stop_run(tmp_path):
    pages = {
        "python": [make_page([make_item("1"), make_item("2"), make_item("3")])]
    }
    details = {"1": make_detail("1"), "3": make_detail("3")}
    client = FakeHHClient(
        pages,
        details,
        detail_errors={"2": HHNotFoundError("vacancy 2 was deleted")},
    )

    stats = run(client, tmp_path, limit=2)

    assert stats["total"] == 2
    assert stats["error_count"] == 1
    assert stats["errors"][0]["stage"] == "detail"
    assert stats["errors"][0]["vacancy_id"] == "2"
    assert client.detail_calls == ["1", "2", "3"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "3"}


def test_failed_detail_is_not_retried_on_later_page(tmp_path):
    pages = {
        "python": [
            make_page([make_item("1"), make_item("2")], pages=2),
            make_page([make_item("2"), make_item("3")], pages=2),
        ]
    }
    details = {"1": make_detail("1"), "3": make_detail("3")}
    client = FakeHHClient(
        pages,
        details,
        detail_errors={"2": HHApiError("temporary problem")},
    )

    stats = run(client, tmp_path, limit=3, per_page=2)

    assert stats["total"] == 2
    assert stats["error_count"] == 1
    assert client.detail_calls == ["1", "2", "3"]
    assert load_collected_ids(csv_path(tmp_path)) == {"1", "3"}


def test_search_failure_moves_to_next_query(tmp_path):
    pages = {"good": [make_page([make_item("1")])]}
    details = {"1": make_detail("1")}
    client = FakeHHClient(
        pages,
        details,
        search_errors={("bad", 0): HHApiError("bad query")},
    )

    stats = run(client, tmp_path, limit=1, queries=["bad", "good"])

    assert stats["total"] == 1
    assert stats["error_count"] == 1
    assert stats["errors"][0]["stage"] == "search"
    assert [call[0] for call in client.search_calls] == ["bad", "good"]


def test_empty_search_results_are_handled(tmp_path):
    client = FakeHHClient({"python": []}, {})

    stats = run(client, tmp_path, limit=5)

    assert stats["total"] == 0
    assert stats["target_reached"] is False
    assert stats["error_count"] == 0
    assert len(client.search_calls) == 1


def test_target_already_reached_makes_no_api_calls(tmp_path):
    data_dir = tmp_path / "data"
    (data_dir / "processed").mkdir(parents=True)
    save_rows(
        data_dir / "processed" / "vacancies.csv",
        [{"vacancy_id": "1"}, {"vacancy_id": "2"}],
    )
    client = FakeHHClient({}, {})

    stats = run(client, tmp_path, limit=2)

    assert stats["total"] == 2
    assert stats["collected_this_run"] == 0
    assert stats["target_reached"] is True
    assert client.search_calls == []
    assert client.detail_calls == []


def test_queries_are_distributed_for_diversity(tmp_path):
    pages = {
        "a": [make_page([make_item("101"), make_item("102"), make_item("103")])],
        "b": [make_page([make_item("201"), make_item("202"), make_item("203")])],
    }
    details = {str(i): make_detail(str(i)) for i in (101, 102, 201, 202)}
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=4, queries=["a", "b"])

    assert stats["total"] == 4
    assert stats["source_counts"] == {"a": 2, "b": 2}
    assert client.detail_calls == ["101", "102", "201", "202"]


def test_missing_salary_is_saved_as_empty_csv_values(tmp_path):
    pages = {
        "python": [
            make_page([make_item("1", salary=None), make_item("2")], pages=1)
        ]
    }
    details = {
        "1": make_detail("1", salary=None),
        "2": make_detail("2"),
    }
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=2)

    rows = load_rows(csv_path(tmp_path))
    by_id = {row["vacancy_id"]: row for row in rows}
    assert by_id["1"]["salary_from"] == ""
    assert by_id["1"]["salary_to"] == ""
    assert by_id["1"]["currency"] == ""
    assert by_id["1"]["salary_gross"] == ""
    assert by_id["2"]["salary_from"] == "900000"
    assert stats["with_salary"] == 1
    assert stats["without_salary"] == 1


def test_limit_larger_than_available_stops_naturally(tmp_path):
    pages = {"python": [make_page([make_item("1"), make_item("2")], pages=1)]}
    details = {"1": make_detail("1"), "2": make_detail("2")}
    client = FakeHHClient(pages, details)

    stats = run(client, tmp_path, limit=5)

    assert stats["total"] == 2
    assert stats["target_reached"] is False
    assert len(client.search_calls) == 1


def test_auth_error_is_saved_in_stats_and_propagated(tmp_path):
    client = FakeHHClient(
        {},
        {},
        search_errors={("python", 0): HHAuthError("no authorized application")},
    )

    with pytest.raises(HHAuthError):
        run(client, tmp_path, limit=5)

    stats_path = tmp_path / "data" / "processed" / "collection_stats.json"
    with open(stats_path, "r", encoding="utf-8") as handle:
        stats = json.load(handle)
    assert stats["total"] == 0
    assert stats["error_count"] == 1
    assert stats["errors"][0]["stage"] == "search"


def test_custom_query_list_is_cleaned_and_deduplicated(tmp_path):
    pages = {"python": [make_page([make_item("1")])]}
    details = {"1": make_detail("1")}
    client = FakeHHClient(pages, details)

    run(client, tmp_path, limit=1, queries=["python", " Python ", "python"])

    assert [call[0] for call in client.search_calls] == ["python"]


def test_invalid_per_page_is_rejected(tmp_path):
    client = FakeHHClient({}, {})

    with pytest.raises(ValueError):
        run(client, tmp_path, limit=1, per_page=101)
