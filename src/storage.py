from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

CSV_FIELDS = [
    "vacancy_id",
    "source",
    "title",
    "employer",
    "city",
    "area_id",
    "salary_from",
    "salary_to",
    "currency",
    "salary_gross",
    "salary_text",
    "experience",
    "experience_id",
    "employment",
    "schedule",
    "work_format",
    "professional_roles",
    "key_skills",
    "published_at",
    "created_at",
    "description",
    "description_snippet",
    "education_level",
    "education_evidence",
    "english_mentioned",
    "english_level",
    "english_evidence",
    "url",
    "source_query",
    "collected_at",
]

REQUIRED_CSV_FIELDS = {
    "vacancy_id",
    "title",
    "city",
    "salary_from",
    "salary_to",
    "currency",
    "salary_gross",
    "experience",
    "published_at",
    "description",
    "url",
    "collected_at",
}


def ensure_data_dirs(data_dir: Path) -> Dict[str, Path]:
    raw_dir = data_dir / "raw"
    processed_dir = data_dir / "processed"
    search_dir = raw_dir / "search"
    vacancies_dir = raw_dir / "vacancies"
    rss_dir = raw_dir / "rss"
    for directory in (raw_dir, processed_dir, search_dir, vacancies_dir, rss_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return {
        "raw": raw_dir,
        "processed": processed_dir,
        "search": search_dir,
        "vacancies": vacancies_dir,
        "rss": rss_dir,
        "csv": processed_dir / "vacancies.csv",
        "stats": processed_dir / "collection_stats.json",
    }


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


def _atomic_write_json(path: Path, payload: Any) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    _atomic_write_text(path, text)


def row_key(row: Dict[str, Any]) -> Tuple[str, str]:
    return (
        str(row.get("source") or "").strip(),
        str(row.get("vacancy_id") or "").strip(),
    )


def load_rows(csv_path: Path) -> List[Dict[str, Any]]:
    if not csv_path.exists():
        return []

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = set(reader.fieldnames or [])
        missing = REQUIRED_CSV_FIELDS - fieldnames
        if missing:
            raise ValueError(
                "CSV {} is missing required columns: {}".format(
                    csv_path, ", ".join(sorted(missing))
                )
            )

        rows: List[Dict[str, Any]] = []
        seen: Set[Tuple[str, str]] = set()
        for raw_row in reader:
            row = {field: raw_row.get(field, "") for field in CSV_FIELDS}
            key = row_key(row)
            if not key[1] or key in seen:
                continue
            row["vacancy_id"] = key[1]
            seen.add(key)
            rows.append(row)

    return rows


def save_rows(csv_path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")

    with open(tmp_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=CSV_FIELDS,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            normalized = {}
            for field in CSV_FIELDS:
                value = row.get(field)
                normalized[field] = "" if value is None else value
            writer.writerow(normalized)

    os.replace(tmp_path, path)


def load_collected_ids(csv_path: Path) -> Set[str]:
    return {str(row["vacancy_id"]) for row in load_rows(csv_path)}


def _safe_vacancy_filename(vacancy_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", str(vacancy_id)).strip("_")
    return cleaned or "unknown"


def save_raw_text_file(path: Path, text: str) -> Path:
    _atomic_write_text(Path(path), text)
    return Path(path)


def save_raw_json_file(path: Path, payload: Any) -> Path:
    _atomic_write_json(Path(path), payload)
    return Path(path)


def save_raw_search(
    search_dir: Path, query_index: int, page: int, payload: Dict[str, Any]
) -> Path:
    path = search_dir / "query_{:02d}_page_{:03d}.json".format(query_index, page)
    _atomic_write_json(path, payload)
    return path


def save_raw_rss(rss_dir: Path, query_index: int, xml_text: str) -> Path:
    path = rss_dir / "query_{:02d}.xml".format(query_index)
    _atomic_write_text(path, xml_text)
    return path


def save_raw_vacancy(
    vacancies_dir: Path, vacancy_id: str, payload: Dict[str, Any]
) -> Path:
    path = vacancies_dir / "{}.json".format(_safe_vacancy_filename(vacancy_id))
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as handle:
                json.load(handle)
            return path
        except (OSError, ValueError):
            pass
    _atomic_write_json(path, payload)
    return path


def save_queries_meta(
    search_dir: Path,
    queries: Sequence[str],
    area: int,
    per_page: int,
    max_pages: int,
    source: str = "hh_api",
) -> Path:
    path = search_dir / "queries.json"
    payload = {
        "source": source,
        "area": area,
        "per_page": per_page,
        "max_pages": max_pages,
        "search_field": "name",
        "order_by": "publication_time",
        "queries": list(queries),
    }
    _atomic_write_json(path, payload)
    return path


def save_stats(stats_path: Path, stats: Dict[str, Any]) -> None:
    _atomic_write_json(stats_path, stats)


def _to_number(value: Any) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip().replace(" ", "").replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _has_text(value: Any) -> bool:
    return bool(str(value or "").strip())


def row_has_salary(row: Dict[str, Any]) -> bool:
    return (
        _to_number(row.get("salary_from")) is not None
        or _to_number(row.get("salary_to")) is not None
    )


def build_stats(
    rows: Sequence[Dict[str, Any]],
    target: int,
    errors: Sequence[Dict[str, Any]],
    started_at: str,
    finished_at: str,
    collected_this_run: int,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ids = {row_key(row) for row in rows if row_key(row)[1]}

    cities = Counter()
    currencies = Counter()
    experiences = Counter()
    sources = Counter()
    data_sources = Counter()
    gross_values = Counter()
    education_counts = Counter()
    english_level_counts = Counter()
    with_salary = 0
    with_description = 0
    with_description_snippet = 0
    with_education = 0
    english_mentioned = 0
    english_not_mentioned = 0

    for row in rows:
        city = str(row.get("city") or "").strip()
        if city:
            cities[city] += 1

        currency = str(row.get("currency") or "").strip()
        if currency:
            currencies[currency] += 1

        experience = str(row.get("experience") or "").strip()
        if experience:
            experiences[experience] += 1

        source = str(row.get("source_query") or "").strip()
        if source:
            sources[source] += 1

        data_source = str(row.get("source") or "").strip()
        if data_source:
            data_sources[data_source] += 1

        gross_value = row.get("salary_gross")
        gross = "" if gross_value is None else str(gross_value).strip().lower()
        if gross in {"true", "false"}:
            gross_values[gross] += 1
        else:
            gross_values["unknown"] += 1

        if row_has_salary(row):
            with_salary += 1

        if _has_text(row.get("description")):
            with_description += 1

        if _has_text(row.get("description_snippet")):
            with_description_snippet += 1

        education = str(row.get("education_level") or "").strip()
        if education:
            with_education += 1
            education_counts[education] += 1

        english_value = row.get("english_mentioned")
        english = "" if english_value is None else str(english_value).strip().lower()
        if english == "true":
            english_mentioned += 1
        elif english == "false":
            english_not_mentioned += 1

        english_level = str(row.get("english_level") or "").strip()
        if english_level:
            english_level_counts[english_level] += 1

    stats: Dict[str, Any] = {
        "total": len(rows),
        "unique_ids": len(ids),
        "with_salary": with_salary,
        "without_salary": len(rows) - with_salary,
        "with_description": with_description,
        "without_description": len(rows) - with_description,
        "with_description_snippet": with_description_snippet,
        "without_description_snippet": len(rows) - with_description_snippet,
        "with_education": with_education,
        "with_english_mentioned": english_mentioned,
        "with_english_not_mentioned": english_not_mentioned,
        "education_counts": dict(education_counts),
        "english_level_counts": dict(english_level_counts),
        "city_count": len(cities),
        "top_cities": [
            {"city": city, "count": count}
            for city, count in cities.most_common(10)
        ],
        "currencies": dict(currencies),
        "experience_counts": dict(experiences),
        "salary_gross_counts": dict(gross_values),
        "source_counts": dict(sources),
        "data_source_counts": dict(data_sources),
        "target": target,
        "target_reached": len(ids) >= target,
        "collected_this_run": collected_this_run,
        "error_count": len(errors),
        "errors": list(errors),
        "started_at": started_at,
        "finished_at": finished_at,
    }
    if context:
        stats.update(context)
    return stats
