import pandas as pd

from scripts.analysis.prepare_vacancies import CSV_FIELDS, prepare
from scripts.analysis.regional_analysis import DATA


def test_preparation_preserves_unmapped_rows_and_audits_removals():
    city = "Алматы"
    review = {
        "source": "rabota_kz", "title": "Role", "city": city, "url": "https://rabota.kz/job",
        "published_at": "2026-11-17T12:00:00+05:00",
        "description": "Some duties", "employer": "Employer",
    }
    rows = [
        {**review, "vacancy_id": "1", "salary_from": "-1", "salary_to": "120"},
        {**review, "vacancy_id": "1"},
        {**review, "vacancy_id": "2"},
        {**review, "vacancy_id": "3", "city": "Ambiguous or unknown", "salary_from": "150",
         "salary_to": "100"},
    ]
    raw = pd.DataFrame(rows, columns=CSV_FIELDS, dtype="string")
    metadata = pd.DataFrame({
        "vacancy_id": ["1", "2", "3"],
        "advertised_country": ["KZ"] * 3,
        "active_at_fetch": [True, False, False],
    })
    areas = pd.read_csv(DATA / "hh_city_regions.csv", dtype={"area_id": "string"})
    wages = pd.read_csv(DATA / "regional_wages.csv")
    merged, audit = prepare(raw, areas, wages, metadata)
    assert merged.vacancy_id.tolist() == ["1", "3"]
    assert merged.published_at.tolist() == ["2026-11-17T07:00:00Z"] * 2
    assert merged.salary_disclosed.tolist() == [True, False]
    assert merged.region.notna().tolist() == [True, False]
    assert audit.rows_removed.sum() == 2
    assert audit.loc[audit.step.str.startswith("Clear"), "rows_updated"].item() == 2


def test_preparation_matches_unique_short_city_but_leaves_ambiguous_city():
    base = {
        "source": "rabota_kz", "title": "Role", "url": "https://rabota.kz/job",
        "published_at": "2026-11-17", "description": "Some duties",
    }
    raw = pd.DataFrame([
        {**base, "vacancy_id": "1", "city": "Шемонаиха"},
        {**base, "vacancy_id": "2", "city": "Аксай"},
        {**base, "vacancy_id": "3", "city": "Актау"},
    ], columns=CSV_FIELDS, dtype="string")
    metadata = pd.DataFrame({
        "vacancy_id": ["1", "2", "3"],
        "advertised_country": ["KZ"] * 3,
        "active_at_fetch": [True] * 3,
    })
    areas = pd.read_csv(DATA / "hh_city_regions.csv", dtype={"area_id": "string"})
    wages = pd.read_csv(DATA / "regional_wages.csv")
    merged, _ = prepare(raw, areas, wages, metadata)
    assert merged.region.fillna("unknown").tolist() == ["Shygys Kazakhstan", "unknown", "Mangystau"]
