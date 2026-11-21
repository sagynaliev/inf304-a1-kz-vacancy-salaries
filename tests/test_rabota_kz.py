from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote, urlparse

import pytest

from hh_api import HHApiError, HHAuthError, HHNotFoundError
from rabota_kz import (
    RabotaKzError,
    collect_rabota_kz,
    ensure_rabota_kz_dirs,
    extract_ssr_cache,
    job_is_active,
    parse_job_page,
    parse_sitemap_entries,
    vacancy_id_from_url,
)
from storage import load_collected_ids, load_rows

FIXED_NOW = "2026-11-18T12:00:00+00:00"


def fixed_now() -> str:
    return FIXED_NOW


def vacancy_id(number: int) -> str:
    return "{:024x}".format(number)


def job_url(vid: str, city: str = "Алматы", title: str = "Test Job") -> str:
    return "https://rabota.kz/job/{}/{}/{}".format(
        quote(city), quote(title), vid
    )


def make_job(
    vid: str,
    title: str = "Test Job",
    salary: dict = None,
    experience: str = "between1And3",
    employment: list = None,
    description: str = "Описание вакансии",
    created_at: str = "2026-11-17T10:00:00.000Z",
    expired_at: str = None,
    visibility: str = "published",
    city: str = "Алматы",
    employer: str = "Test Company",
    skills: list = None,
):
    if salary is None:
        salary = {"from": 300000, "to": 500000, "currency": "KZT"}
    if employment is None:
        employment = ["full"]
    if skills is None:
        skills = ["Python", "SQL"]
    return {
        "_id": vid,
        "position": title,
        "company": {"displayedName": employer, "name": employer},
        "location": {"name": city},
        "salary": salary,
        "jobExperience": experience,
        "jobEmployment": employment,
        "skills": skills,
        "description": description,
        "createdAt": created_at,
        "expiredAt": expired_at,
        "jobVisibility": visibility,
    }


def make_json_ld(
    vid: str,
    title: str = "Test Job",
    description: str = "Описание вакансии",
    salary=None,
    city: str = "Алматы",
    employer: str = "Test Company",
    date_posted: str = "2026-11-17",
    valid_through: str = None,
):
    payload = {
        "@context": "http://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": description,
        "datePosted": date_posted,
        "employmentType": "full-time",
        "hiringOrganization": {"@type": "Organization", "name": employer},
        "jobLocation": {
            "@type": "Place",
            "address": {
                "@type": "PostalAddress",
                "addressCountry": "KZ",
                "addressLocality": city,
            },
        },
    }
    if salary is not None:
        payload["baseSalary"] = salary
    if valid_through is not None:
        payload["validThrough"] = valid_through
    return payload


def page_html(job: dict, json_ld: dict) -> str:
    cache = [
        [
            json.dumps({"queryID": "JobPageNodeQuery", "variables": {}}),
            {"data": {"job": job}},
        ]
    ]
    return (
        "<html><head>"
        '<script type="application/ld+json">{}</script>'
        "</head><body>"
        "<script>window.ssrRelayCache={};</script>"
        "</body></html>"
    ).format(
        json.dumps(json_ld, ensure_ascii=False),
        json.dumps(cache, ensure_ascii=False),
    )


def make_sitemap(entries) -> str:
    urls = "".join(
        "<url><loc>{}</loc><lastmod>{}</lastmod></url>".format(url, lastmod)
        for url, lastmod in entries
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "{}</urlset>".format(urls)
    )


class FakeRabotaClient:
    base_url = "https://rabota.kz"

    def __init__(self, sitemap_xml: str, pages: dict, errors: dict = None):
        self.sitemap_xml = sitemap_xml
        self.pages = pages
        self.errors = errors or {}
        self.calls = []

    def get_text(self, path: str, params=None) -> str:
        self.calls.append(path)
        if path == "/sitemap/job.xml":
            return self.sitemap_xml
        error = self.errors.get(path)
        if error is not None:
            raise error
        if path in self.pages:
            return self.pages[path]
        raise AssertionError("unexpected path {}".format(path))


def page_path(url: str) -> str:
    return urlparse(url).path


def run_rabota(client, tmp_path, **kwargs):
    options = {
        "limit": 50,
        "data_dir": tmp_path / "data",
        "now": fixed_now,
    }
    options.update(kwargs)
    return collect_rabota_kz(client, **options)


def csv_path(tmp_path):
    return tmp_path / "data" / "processed" / "rabota_kz_vacancies.csv"


def test_vacancy_id_from_url():
    vid = vacancy_id(1)
    assert vacancy_id_from_url(job_url(vid)) == vid
    assert vacancy_id_from_url("https://rabota.kz/job/city/title/not-an-id") is None


def test_parse_sitemap_filters_and_sorts():
    first = vacancy_id(1)
    second = vacancy_id(2)
    xml = make_sitemap(
        [
            (job_url(first), "2026-11-17T10:00:00.000Z"),
            (job_url(second), "2026-11-18T10:00:00.000Z"),
            ("https://rabota.kz/company/abc", "2026-11-18T11:00:00.000Z"),
            ("https://example.com/job/x", "2026-11-18T11:00:00.000Z"),
            (job_url(first), "2026-11-16T10:00:00.000Z"),
        ]
    )

    entries = parse_sitemap_entries(xml)

    assert [entry["id"] for entry in entries] == [second, first]
    assert entries[0]["lastmod"] == "2026-11-18T10:00:00.000Z"


def test_parse_sitemap_rejects_broken_xml():
    with pytest.raises(RabotaKzError):
        parse_sitemap_entries("<urlset><url>")


def test_parse_job_page_extracts_structured_fields():
    vid = vacancy_id(10)
    url = job_url(vid)
    job = make_job(
        vid,
        salary={"from": 300000, "to": 500000, "currency": "KZT"},
        experience="between1And3",
        employment=["full", "remote"],
        skills=["Python", "SQL"],
        description=(
            "Требуется высшее образование. Английский язык B2. "
            "Опыт работы от 1 года."
        ),
    )
    json_ld = make_json_ld(vid)

    row, parsed_job, parsed_ld = parse_job_page(
        page_html(job, json_ld), url, FIXED_NOW
    )

    assert parsed_job["_id"] == vid
    assert parsed_ld["@type"] == "JobPosting"
    assert row["vacancy_id"] == vid
    assert row["source"] == "rabota_kz"
    assert row["title"] == "Test Job"
    assert row["employer"] == "Test Company"
    assert row["city"] == "Алматы"
    assert row["salary_from"] == 300000
    assert row["salary_to"] == 500000
    assert row["currency"] == "KZT"
    assert row["salary_gross"] is None
    assert row["experience"] == "От 1 до 3 лет"
    assert row["experience_id"] == "between1And3"
    assert "Полная занятость" in row["employment"]
    assert "Удалённая работа" in row["employment"]
    assert row["work_format"] == "Удалённо"
    assert row["key_skills"] == "Python; SQL"
    assert row["description"] == job["description"]
    assert row["description_snippet"] is None
    assert row["education_level"] == "высшее"
    assert row["english_mentioned"] is True
    assert row["english_level"] == "B2"
    assert row["published_at"] == "2026-11-17T10:00:00.000Z"
    assert row["url"] == url
    assert row["source_query"] == "rabota_kz_sitemap"
    assert row["collected_at"] == FIXED_NOW


def test_parse_job_page_missing_salary():
    vid = vacancy_id(11)
    job = make_job(vid, salary={"from": None, "to": None, "currency": "KZT"})
    json_ld = make_json_ld(vid)

    row, _, _ = parse_job_page(page_html(job, json_ld), job_url(vid), FIXED_NOW)

    assert row["salary_from"] is None
    assert row["salary_to"] is None
    assert row["currency"] is None


def test_parse_job_page_uses_json_ld_salary_fallback():
    vid = vacancy_id(12)
    job = make_job(vid)
    job.pop("salary")
    json_ld = make_json_ld(
        vid,
        salary={
            "@type": "MonetaryAmount",
            "currency": "USD",
            "value": {"minValue": 1000, "maxValue": 2000},
        },
        valid_through="2026-12-31T00:00:00Z",
    )

    row, _, _ = parse_job_page(page_html(job, json_ld), job_url(vid), FIXED_NOW)

    assert row["salary_from"] == 1000
    assert row["salary_to"] == 2000
    assert row["currency"] == "USD"


def test_parse_job_page_requires_job_posting_data():
    with pytest.raises(RabotaKzError):
        parse_job_page("<html><body>empty</body></html>", job_url(vacancy_id(13)), FIXED_NOW)


def test_extract_ssr_cache_handles_nested_arrays():
    vid = vacancy_id(14)
    job = make_job(vid)
    cache = extract_ssr_cache(page_html(job, make_json_ld(vid)))

    assert len(cache) == 1
    assert cache[0][1]["data"]["job"]["_id"] == vid


def test_job_is_active():
    from datetime import datetime, timezone

    now = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)

    assert job_is_active({"jobVisibility": "published"}, now) is True
    assert job_is_active(
        {"jobVisibility": "published", "expiredAt": "2026-11-19T00:00:00Z"},
        now,
    ) is True
    assert job_is_active(
        {"jobVisibility": "published", "expiredAt": "2026-11-17T00:00:00Z"},
        now,
    ) is False
    assert job_is_active({"jobVisibility": "draft"}, now) is False
    assert job_is_active(
        {"jobVisibility": "published"},
        now,
        {"validThrough": "2026-11-17T00:00:00Z"},
    ) is False
    assert job_is_active(
        {"jobVisibility": "published"},
        now,
        {"validThrough": "2026-11-19T00:00:00Z"},
    ) is True


def test_collector_saves_limit_csv_raw_and_stats(tmp_path):
    entries = []
    pages = {}
    for number in range(1, 3):
        vid = vacancy_id(number)
        url = job_url(vid, title="Job {}".format(number))
        entries.append((url, "2026-11-18T10:00:00.000Z"))
        pages[page_path(url)] = page_html(
            make_job(vid, title="Job {}".format(number)),
            make_json_ld(vid, title="Job {}".format(number)),
        )
    client = FakeRabotaClient(make_sitemap(entries), pages)

    stats = run_rabota(client, tmp_path, limit=2)

    assert stats["total"] == 2
    assert stats["unique_ids"] == 2
    assert stats["collected_this_run"] == 2
    assert stats["with_salary"] == 2
    assert stats["with_description"] == 2
    assert stats["with_education"] == 0
    assert stats["target_reached"] is True
    assert load_collected_ids(csv_path(tmp_path)) == {
        vacancy_id(1),
        vacancy_id(2),
    }
    assert client.calls == [
        "/sitemap/job.xml",
        page_path(job_url(vacancy_id(1), title="Job 1")),
        page_path(job_url(vacancy_id(2), title="Job 2")),
    ]

    data_dir = tmp_path / "data"
    assert (data_dir / "raw" / "rabota_kz" / "sitemap" / "job.xml").exists()
    assert (
        data_dir
        / "raw"
        / "rabota_kz"
        / "vacancies"
        / "{}.json".format(vacancy_id(1))
    ).exists()
    assert (data_dir / "processed" / "rabota_kz_stats.json").exists()


def test_collector_resume_skips_existing_ids(tmp_path):
    entries = []
    pages = {}
    for number in range(1, 3):
        vid = vacancy_id(number)
        url = job_url(vid)
        entries.append((url, "2026-11-18T10:00:00.000Z"))
        pages[page_path(url)] = page_html(
            make_job(vid), make_json_ld(vid)
        )

    first_client = FakeRabotaClient(make_sitemap(entries), pages)
    first_stats = run_rabota(first_client, tmp_path, limit=1)
    assert first_stats["total"] == 1

    second_client = FakeRabotaClient(make_sitemap(entries), pages)
    second_stats = run_rabota(second_client, tmp_path, limit=2)

    assert second_stats["total"] == 2
    assert second_stats["collected_this_run"] == 1
    assert second_client.calls == [
        "/sitemap/job.xml",
        page_path(job_url(vacancy_id(2))),
    ]
    assert load_collected_ids(csv_path(tmp_path)) == {
        vacancy_id(1),
        vacancy_id(2),
    }


def test_collector_page_error_is_recorded_and_continues(tmp_path):
    entries = []
    pages = {}
    for number in range(1, 4):
        vid = vacancy_id(number)
        url = job_url(vid)
        entries.append((url, "2026-11-18T10:00:00.000Z"))
        pages[page_path(url)] = page_html(make_job(vid), make_json_ld(vid))

    broken_path = page_path(job_url(vacancy_id(2)))
    client = FakeRabotaClient(
        make_sitemap(entries),
        pages,
        errors={broken_path: HHNotFoundError("vacancy deleted")},
    )

    stats = run_rabota(client, tmp_path, limit=2)

    assert stats["total"] == 2
    assert stats["error_count"] == 1
    assert stats["errors"][0]["vacancy_id"] == vacancy_id(2)
    assert load_collected_ids(csv_path(tmp_path)) == {
        vacancy_id(1),
        vacancy_id(3),
    }


def test_collector_auth_error_propagates_and_saves_stats(tmp_path):
    vid = vacancy_id(1)
    url = job_url(vid)
    client = FakeRabotaClient(
        make_sitemap([(url, "2026-11-18T10:00:00.000Z")]),
        {},
        errors={page_path(url): HHAuthError("access denied")},
    )

    with pytest.raises(HHAuthError):
        run_rabota(client, tmp_path, limit=1)

    stats_path = tmp_path / "data" / "processed" / "rabota_kz_stats.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    assert stats["total"] == 0
    assert stats["error_count"] == 1


def test_collector_skips_inactive_vacancies(tmp_path):
    expired_id = vacancy_id(1)
    active_id = vacancy_id(2)
    expired_url = job_url(expired_id)
    active_url = job_url(active_id)
    client = FakeRabotaClient(
        make_sitemap(
            [
                (expired_url, "2026-11-18T10:00:00.000Z"),
                (active_url, "2026-11-17T10:00:00.000Z"),
            ]
        ),
        {
            page_path(expired_url): page_html(
                make_job(expired_id, expired_at="2026-11-17T00:00:00.000Z"),
                make_json_ld(expired_id),
            ),
            page_path(active_url): page_html(
                make_job(active_id), make_json_ld(active_id)
            ),
        },
    )

    stats = run_rabota(client, tmp_path, limit=1)

    assert stats["total"] == 1
    assert stats["skipped_inactive"] == 1
    assert load_collected_ids(csv_path(tmp_path)) == {active_id}


def test_collector_stops_when_sitemap_has_fewer_candidates(tmp_path):
    vid = vacancy_id(1)
    url = job_url(vid)
    client = FakeRabotaClient(
        make_sitemap([(url, "2026-11-18T10:00:00.000Z")]),
        {page_path(url): page_html(make_job(vid), make_json_ld(vid))},
    )

    stats = run_rabota(client, tmp_path, limit=5)

    assert stats["total"] == 1
    assert stats["target_reached"] is False
    assert stats["sitemap_candidates"] == 1


def test_collector_reuses_raw_cache_without_network(tmp_path):
    vid = vacancy_id(1)
    url = job_url(vid)
    paths = ensure_rabota_kz_dirs(tmp_path / "data")
    raw_payload = {
        "source": "rabota_kz",
        "url": url,
        "fetched_at": FIXED_NOW,
        "job": make_job(vid),
        "json_ld": make_json_ld(vid),
    }
    (paths["vacancies"] / "{}.json".format(vid)).write_text(
        json.dumps(raw_payload, ensure_ascii=False), encoding="utf-8"
    )
    client = FakeRabotaClient(
        make_sitemap([(url, "2026-11-18T10:00:00.000Z")]), {}
    )

    stats = run_rabota(client, tmp_path, limit=1)

    assert stats["total"] == 1
    assert client.calls == ["/sitemap/job.xml"]


def test_collector_counts_education_and_english(tmp_path):
    first_id = vacancy_id(1)
    second_id = vacancy_id(2)
    first_url = job_url(first_id)
    second_url = job_url(second_id)
    client = FakeRabotaClient(
        make_sitemap(
            [
                (first_url, "2026-11-18T10:00:00.000Z"),
                (second_url, "2026-11-17T10:00:00.000Z"),
            ]
        ),
        {
            page_path(first_url): page_html(
                make_job(
                    first_id,
                    description="Высшее образование. Английский язык B2.",
                ),
                make_json_ld(first_id),
            ),
            page_path(second_url): page_html(
                make_job(
                    second_id,
                    description="Среднее специальное образование. Английский не требуется.",
                ),
                make_json_ld(second_id),
            ),
        },
    )

    stats = run_rabota(client, tmp_path, limit=2)

    assert stats["with_education"] == 2
    assert stats["with_english_mentioned"] == 1
    assert stats["with_english_not_mentioned"] == 1
    assert stats["education_counts"]["высшее"] == 1
    assert stats["english_level_counts"]["B2"] == 1
    rows = {row["vacancy_id"]: row for row in load_rows(csv_path(tmp_path))}
    assert rows[first_id]["english_mentioned"] == "True"
    assert rows[second_id]["english_mentioned"] == "False"


def test_limit_zero_does_not_touch_sitemap(tmp_path):
    client = FakeRabotaClient("", {})

    stats = run_rabota(client, tmp_path, limit=0)

    assert stats["total"] == 0
    assert stats["target_reached"] is True
    assert client.calls == []


def test_parse_job_page_falls_back_to_json_ld_when_ssr_is_broken():
    vid = vacancy_id(15)
    url = job_url(vid)
    json_ld = make_json_ld(vid, title="JSON-LD Job", description="Описание")
    html_text = (
        '<script type="application/ld+json">{}</script>'
        "<script>window.ssrRelayCache=[broken;</script>"
    ).format(json.dumps(json_ld, ensure_ascii=False))

    row, job, parsed_ld = parse_job_page(html_text, url, FIXED_NOW)

    assert job == {}
    assert parsed_ld["title"] == "JSON-LD Job"
    assert row["title"] == "JSON-LD Job"
    assert row["description"] == "Описание"


def test_collector_skips_vacancy_with_expired_valid_through(tmp_path):
    expired_id = vacancy_id(1)
    active_id = vacancy_id(2)
    expired_url = job_url(expired_id)
    active_url = job_url(active_id)
    client = FakeRabotaClient(
        make_sitemap(
            [
                (expired_url, "2026-11-18T10:00:00.000Z"),
                (active_url, "2026-11-17T10:00:00.000Z"),
            ]
        ),
        {
            page_path(expired_url): page_html(
                make_job(expired_id),
                make_json_ld(
                    expired_id, valid_through="2026-11-17T00:00:00Z"
                ),
            ),
            page_path(active_url): page_html(
                make_job(active_id),
                make_json_ld(
                    active_id, valid_through="2026-11-19T00:00:00Z"
                ),
            ),
        },
    )

    stats = run_rabota(client, tmp_path, limit=1)

    assert stats["total"] == 1
    assert stats["skipped_inactive"] == 1
    assert load_collected_ids(csv_path(tmp_path)) == {active_id}


def test_employment_ids_are_mapped_to_readable_labels():
    vid = vacancy_id(16)
    job = make_job(vid, employment=["intern", "freelance", "watch"])
    json_ld = make_json_ld(vid)

    row, _, _ = parse_job_page(page_html(job, json_ld), job_url(vid), FIXED_NOW)

    assert row["employment"] == "Стажировка; Фриланс; Вахта"


def test_archival_mode_keeps_a_public_expired_ad(tmp_path):
    expired_id = vacancy_id(1)
    url = job_url(expired_id)
    client = FakeRabotaClient(
        make_sitemap([(url, "2026-11-17T00:00:00Z")]),
        {page_path(url): page_html(
            make_job(expired_id, expired_at="2026-11-17T00:00:00Z"),
            make_json_ld(expired_id),
        )},
    )
    stats = run_rabota(client, tmp_path, limit=1, include_inactive=True)
    assert stats["include_inactive"]
    archive = csv_path(tmp_path).with_name("rabota_kz_archive.csv")
    assert load_collected_ids(archive) == {expired_id}
    assert not csv_path(tmp_path).exists()
    saved = tmp_path / "data" / "raw" / "rabota_kz" / "vacancies" / f"{expired_id}.json"
    assert saved.is_file()
