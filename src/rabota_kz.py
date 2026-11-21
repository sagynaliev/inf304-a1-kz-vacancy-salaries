from __future__ import annotations

import html as html_module
import json
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

from config import utc_now_iso
from hh_api import HHApiError, HHAuthError, HHClient, HHNotFoundError
from requirements import extract_requirements
from storage import (
    build_stats,
    load_rows,
    save_raw_json_file,
    save_raw_text_file,
    save_rows,
    save_stats,
)

LOGGER = logging.getLogger("rabota_kz_collector")

RABOTA_BASE_URL = "https://rabota.kz"
RABOTA_SITEMAP_PATH = "/sitemap/job.xml"
SOURCE = "rabota_kz"
SOURCE_QUERY = "rabota_kz_sitemap"

EXPERIENCE_LABELS = {
    "noMatter": "Не имеет значения",
    "noExperience": "Нет опыта",
    "between1And3": "От 1 до 3 лет",
    "between3And6": "От 3 до 6 лет",
    "moreThan6": "Более 6 лет",
}

EMPLOYMENT_LABELS = {
    "full": "Полная занятость",
    "partial": "Частичная занятость",
    "remote": "Удалённая работа",
    "shift": "Сменная работа",
    "project": "Проектная работа",
    "intern": "Стажировка",
    "internship": "Стажировка",
    "freelance": "Фриланс",
    "watch": "Вахта",
    "volunteer": "Волонтёрство",
}

_VACANCY_ID_RE = re.compile(r"/([0-9a-f]{24})/?$", re.IGNORECASE)
_LD_JSON_RE = re.compile(
    r"<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)


class RabotaKzError(HHApiError):
    """rabota.kz source error."""


def _clean_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _to_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip().replace(" ", "").replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _join_names(items: Any) -> str:
    if not isinstance(items, list):
        return ""
    names = []
    for item in items:
        if isinstance(item, dict):
            name = _clean_text(item.get("name"))
        else:
            name = _clean_text(item)
        if name:
            names.append(name)
    return "; ".join(names)


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    text = _clean_text(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def extract_ssr_cache(html_text: str) -> List[Any]:
    marker = "window.ssrRelayCache="
    marker_index = html_text.find(marker)
    if marker_index < 0:
        return []

    start = html_text.find("[", marker_index)
    if start < 0:
        return []

    depth = 0
    in_string = False
    escaped = False
    end = None
    for index in range(start, len(html_text)):
        char = html_text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        else:
            if char == '"':
                in_string = True
            elif char == "[":
                depth += 1
            elif char == "]":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break

    if end is None:
        raise RabotaKzError("unterminated ssrRelayCache JSON")

    try:
        payload = json.loads(html_text[start:end])
    except ValueError as exc:
        raise RabotaKzError("invalid ssrRelayCache JSON: {}".format(exc)) from exc
    return payload if isinstance(payload, list) else []


def extract_job_from_cache(cache: Sequence[Any]) -> Optional[Dict[str, Any]]:
    for entry in cache:
        if not isinstance(entry, (list, tuple)) or len(entry) < 2:
            continue
        value = entry[1]
        if not isinstance(value, dict):
            continue
        data = value.get("data")
        if not isinstance(data, dict):
            continue
        job = data.get("job")
        if isinstance(job, dict) and job.get("_id"):
            return job
    return None


def extract_json_ld_job(html_text: str) -> Optional[Dict[str, Any]]:
    for block in _LD_JSON_RE.findall(html_text):
        try:
            payload = json.loads(html_module.unescape(block))
        except ValueError:
            continue
        candidates = payload if isinstance(payload, list) else [payload]
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            types = candidate.get("@type")
            if types == "JobPosting" or (
                isinstance(types, list) and "JobPosting" in types
            ):
                return candidate
    return None


def vacancy_id_from_url(url: str) -> Optional[str]:
    path = urlparse(url).path
    match = _VACANCY_ID_RE.search(path)
    return match.group(1) if match else None


def parse_sitemap_entries(xml_text: str) -> List[Dict[str, str]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise RabotaKzError("invalid sitemap XML: {}".format(exc)) from exc

    entries: List[Dict[str, str]] = []
    seen = set()

    for element in root.iter():
        if _local_name(element.tag) != "url":
            continue
        loc = ""
        lastmod = ""
        for child in element:
            name = _local_name(child.tag)
            if name == "loc":
                loc = (child.text or "").strip()
            elif name == "lastmod":
                lastmod = (child.text or "").strip()

        if not loc:
            continue
        parsed = urlparse(loc)
        if parsed.netloc not in {"rabota.kz", "www.rabota.kz"}:
            continue
        if not parsed.path.startswith("/job/"):
            continue

        vacancy_id = vacancy_id_from_url(loc)
        if not vacancy_id or vacancy_id in seen:
            continue
        seen.add(vacancy_id)
        entries.append({"id": vacancy_id, "url": loc, "lastmod": lastmod})

    entries.sort(key=lambda entry: entry.get("lastmod", ""), reverse=True)
    return entries


def _salary_from_data(
    job: Dict[str, Any], json_ld: Dict[str, Any]
) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    salary = job.get("salary")
    salary = salary if isinstance(salary, dict) else {}

    salary_from = _to_number(salary.get("from"))
    salary_to = _to_number(salary.get("to"))
    currency = _clean_text(salary.get("currency"))

    if salary_from is None and salary_to is None:
        base_salary = json_ld.get("baseSalary")
        if isinstance(base_salary, dict):
            value = base_salary.get("value")
            if isinstance(value, dict):
                salary_from = _to_number(value.get("minValue"))
                salary_to = _to_number(value.get("maxValue"))
                if salary_from is None and salary_to is None:
                    amount = _to_number(value.get("value"))
                    if amount is not None:
                        salary_from = amount
                        salary_to = amount
            else:
                amount = _to_number(value)
                if amount is not None:
                    salary_from = amount
                    salary_to = amount
            currency = _clean_text(base_salary.get("currency")) or currency

    return salary_from, salary_to, currency


def row_from_data(
    job: Dict[str, Any],
    json_ld: Dict[str, Any],
    url: str,
    collected_at: str,
) -> Dict[str, Any]:
    job = job or {}
    json_ld = json_ld or {}

    vacancy_id = vacancy_id_from_url(url) or _clean_text(job.get("_id"))
    if not vacancy_id:
        raise RabotaKzError("could not determine vacancy id from {}".format(url))

    company = job.get("company") if isinstance(job.get("company"), dict) else {}
    location = job.get("location") if isinstance(job.get("location"), dict) else {}
    address = (
        json_ld.get("jobLocation", {}).get("address", {})
        if isinstance(json_ld.get("jobLocation"), dict)
        else {}
    )

    title = _clean_text(job.get("position")) or _clean_text(json_ld.get("title"))
    employer = (
        _clean_text(company.get("displayedName"))
        or _clean_text(company.get("name"))
        or _clean_text(
            json_ld.get("hiringOrganization", {}).get("name")
            if isinstance(json_ld.get("hiringOrganization"), dict)
            else None
        )
    )
    city = _clean_text(location.get("name")) or _clean_text(
        address.get("addressLocality") if isinstance(address, dict) else None
    )

    salary_from, salary_to, currency = _salary_from_data(job, json_ld)
    if salary_from is None and salary_to is None:
        currency = None

    experience_id = _clean_text(job.get("jobExperience"))
    experience = EXPERIENCE_LABELS.get(experience_id) if experience_id else None

    employment_ids = [
        str(item) for item in (job.get("jobEmployment") or []) if item is not None
    ]
    employment_labels = [
        EMPLOYMENT_LABELS.get(item, item) for item in employment_ids
    ]
    employment = "; ".join(employment_labels) or None

    if "remote" in employment_ids:
        work_format = "Удалённо"
    elif "hybrid" in employment_ids:
        work_format = "Гибрид"
    else:
        work_format = ""

    description = _clean_text(job.get("description")) or _clean_text(
        json_ld.get("description")
    )
    key_skills = _join_names(job.get("skills"))
    requirements = extract_requirements(
        "\n".join(part for part in (description, key_skills) if part)
    )

    published_at = _clean_text(job.get("createdAt")) or _clean_text(
        json_ld.get("datePosted")
    )

    return {
        "vacancy_id": vacancy_id,
        "source": SOURCE,
        "title": title,
        "employer": employer,
        "city": city,
        "area_id": None,
        "salary_from": salary_from,
        "salary_to": salary_to,
        "currency": currency,
        "salary_gross": None,
        "salary_text": None,
        "experience": experience,
        "experience_id": experience_id,
        "employment": employment,
        "schedule": None,
        "work_format": work_format,
        "professional_roles": _join_names(json_ld.get("occupationalCategory"))
        if isinstance(json_ld.get("occupationalCategory"), list)
        else (_clean_text(json_ld.get("occupationalCategory")) or ""),
        "key_skills": key_skills,
        "published_at": published_at,
        "created_at": published_at,
        "description": description,
        "description_snippet": None,
        "education_level": requirements["education_level"],
        "education_evidence": requirements["education_evidence"],
        "english_mentioned": requirements["english_mentioned"],
        "english_level": requirements["english_level"],
        "english_evidence": requirements["english_evidence"],
        "url": url,
        "source_query": SOURCE_QUERY,
        "collected_at": collected_at,
    }


def parse_job_page(
    html_text: str, url: str, collected_at: str
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    try:
        cache = extract_ssr_cache(html_text)
    except RabotaKzError:
        cache = []
    job = extract_job_from_cache(cache) or {}
    json_ld = extract_json_ld_job(html_text) or {}

    if not job and not json_ld:
        raise RabotaKzError(
            "no JobPosting data found in {}".format(url)
        )

    row = row_from_data(job, json_ld, url, collected_at)
    return row, job, json_ld


def job_is_active(
    job: Dict[str, Any],
    now_dt: datetime,
    json_ld: Optional[Dict[str, Any]] = None,
) -> bool:
    visibility = _clean_text(job.get("jobVisibility"))
    if visibility and visibility != "published":
        return False
    expired_at = _parse_iso_datetime(job.get("expiredAt"))
    if expired_at is not None and expired_at < now_dt:
        return False
    valid_through = _parse_iso_datetime((json_ld or {}).get("validThrough"))
    if valid_through is not None and valid_through < now_dt:
        return False
    return True


def ensure_rabota_kz_dirs(data_dir: Path) -> Dict[str, Path]:
    data_dir = Path(data_dir)
    processed_dir = data_dir / "processed"
    raw_dir = data_dir / "raw" / "rabota_kz"
    sitemap_dir = raw_dir / "sitemap"
    vacancies_dir = raw_dir / "vacancies"
    for directory in (processed_dir, sitemap_dir, vacancies_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return {
        "processed": processed_dir,
        "raw": raw_dir,
        "sitemap": sitemap_dir,
        "vacancies": vacancies_dir,
        "csv": processed_dir / "rabota_kz_vacancies.csv",
        "stats": processed_dir / "rabota_kz_stats.json",
        "sitemap_file": sitemap_dir / "job.xml",
        "sitemap_meta": sitemap_dir / "sitemap_meta.json",
    }


def _raw_vacancy_path(vacancies_dir: Path, vacancy_id: str) -> Path:
    return vacancies_dir / "{}.json".format(vacancy_id)


def _save_raw_vacancy(
    vacancies_dir: Path, vacancy_id: str, payload: Dict[str, Any]
) -> Path:
    path = _raw_vacancy_path(vacancies_dir, vacancy_id)
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as handle:
                json.load(handle)
            return path
        except (OSError, ValueError):
            pass
    return save_raw_json_file(path, payload)


def _load_raw_vacancy(
    vacancies_dir: Path, vacancy_id: str
) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
    path = _raw_vacancy_path(vacancies_dir, vacancy_id)
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    job = payload.get("job")
    json_ld = payload.get("json_ld")
    return (
        job if isinstance(job, dict) else {},
        json_ld if isinstance(json_ld, dict) else {},
    )


def collect_rabota_kz(
    client: HHClient,
    limit: int = 50,
    data_dir: Path = Path("data"),
    csv_path: Optional[Path] = None,
    stats_path: Optional[Path] = None,
    max_consecutive_errors: int = 10,
    now: Callable[[], str] = utc_now_iso,
    logger: logging.Logger = LOGGER,
    include_inactive: bool = False,
) -> Dict[str, Any]:
    if limit < 0:
        raise ValueError("limit must be >= 0")
    if max_consecutive_errors < 1:
        raise ValueError("max_consecutive_errors must be >= 1")

    paths = ensure_rabota_kz_dirs(Path(data_dir))
    if include_inactive:
        paths["csv"] = paths["processed"] / "rabota_kz_archive.csv"
        paths["stats"] = paths["processed"] / "rabota_kz_archive_stats.json"
        paths["sitemap_file"] = paths["sitemap_file"].with_name("archive_jobs.xml")
        paths["sitemap_meta"] = paths["sitemap_meta"].with_name("archive_sitemap_meta.json")
    csv_path = Path(csv_path) if csv_path else paths["csv"]
    stats_path = Path(stats_path) if stats_path else paths["stats"]

    rows = load_rows(csv_path)
    known_ids = {str(row["vacancy_id"]) for row in rows}
    errors: List[Dict[str, Any]] = []
    collected_this_run = 0
    skipped_inactive = 0
    started_at = now()

    context = {
        "source": SOURCE,
        "include_inactive": include_inactive,
        "sitemap_url": RABOTA_BASE_URL + RABOTA_SITEMAP_PATH,
        "area": "KZ",
        "queries": [SOURCE_QUERY],
        "per_page": None,
        "max_pages": None,
    }

    logger.info(
        "rabota.kz target: %s unique vacancies; already collected: %s",
        limit,
        len(known_ids),
    )

    if len(known_ids) >= limit:
        finished_at = now()
        stats = build_stats(
            rows,
            limit,
            errors,
            started_at,
            finished_at,
            collected_this_run,
            context,
        )
        save_stats(stats_path, stats)
        logger.info("Target already reached. CSV: %s", csv_path)
        return stats

    consecutive_errors = 0
    sitemap_entries: List[Dict[str, str]] = []

    try:
        try:
            sitemap_text = client.get_text(RABOTA_SITEMAP_PATH)
        except HHAuthError as exc:
            errors.append({"stage": "sitemap", "error": str(exc)})
            raise
        except HHApiError as exc:
            errors.append({"stage": "sitemap", "error": str(exc)})
            raise RabotaKzError(
                "could not load rabota.kz sitemap: {}".format(exc)
            ) from exc

        save_raw_text_file(paths["sitemap_file"], sitemap_text)
        sitemap_entries = parse_sitemap_entries(sitemap_text)
        if not sitemap_entries:
            raise RabotaKzError(
                "rabota.kz sitemap contains no job URLs"
            )

        save_raw_json_file(
            paths["sitemap_meta"],
            {
                "source": SOURCE,
                "sitemap_url": RABOTA_BASE_URL + RABOTA_SITEMAP_PATH,
                "fetched_at": now(),
                "candidate_count": len(sitemap_entries),
            },
        )
        context["sitemap_candidates"] = len(sitemap_entries)

        logger.info(
            "Sitemap candidates: %s; need %s",
            len(sitemap_entries),
            limit - len(known_ids),
        )

        if limit > len(known_ids) + len(sitemap_entries):
            logger.warning(
                "Requested %s vacancies, but the sitemap currently has only %s "
                "candidate URLs.",
                limit,
                len(sitemap_entries),
            )

        now_dt = _parse_iso_datetime(now()) or datetime.now(timezone.utc)

        for entry in sitemap_entries:
            if len(known_ids) >= limit:
                break

            vacancy_id = entry["id"]
            url = entry["url"]
            if vacancy_id in known_ids:
                continue

            cached = _load_raw_vacancy(paths["vacancies"], vacancy_id)
            if cached is not None:
                job, json_ld = cached
                if not include_inactive and not job_is_active(job, now_dt, json_ld):
                    skipped_inactive += 1
                    continue
                try:
                    row = row_from_data(job, json_ld, url, now())
                except (RabotaKzError, TypeError, ValueError) as exc:
                    errors.append(
                        {
                            "stage": "raw_parse",
                            "vacancy_id": vacancy_id,
                            "url": url,
                            "error": str(exc),
                        }
                    )
                    continue

                rows.append(row)
                known_ids.add(vacancy_id)
                collected_this_run += 1
                save_rows(csv_path, rows)
                logger.info(
                    "  [%s/%s] %s | %s | %s (raw cache)",
                    len(known_ids),
                    limit,
                    vacancy_id,
                    row.get("title"),
                    row.get("city"),
                )
                continue

            try:
                html_text = client.get_text(urlparse(url).path)
            except HHNotFoundError as exc:
                errors.append(
                    {
                        "stage": "page",
                        "vacancy_id": vacancy_id,
                        "url": url,
                        "error": str(exc),
                    }
                )
                logger.warning("Vacancy %s is unavailable: %s", vacancy_id, exc)
                continue
            except HHAuthError as exc:
                errors.append(
                    {
                        "stage": "page",
                        "vacancy_id": vacancy_id,
                        "url": url,
                        "error": str(exc),
                    }
                )
                raise
            except HHApiError as exc:
                errors.append(
                    {
                        "stage": "page",
                        "vacancy_id": vacancy_id,
                        "url": url,
                        "error": str(exc),
                    }
                )
                consecutive_errors += 1
                logger.warning(
                    "Could not load vacancy %s: %s", vacancy_id, exc
                )
                if consecutive_errors >= max_consecutive_errors:
                    raise RabotaKzError(
                        "too many consecutive page errors; stopping"
                    ) from exc
                continue

            try:
                row, job, json_ld = parse_job_page(html_text, url, now())
            except (RabotaKzError, TypeError, ValueError) as exc:
                errors.append(
                    {
                        "stage": "parse",
                        "vacancy_id": vacancy_id,
                        "url": url,
                        "error": str(exc),
                    }
                )
                consecutive_errors += 1
                logger.warning(
                    "Could not parse vacancy %s: %s", vacancy_id, exc
                )
                if consecutive_errors >= max_consecutive_errors:
                    raise RabotaKzError(
                        "too many consecutive parse errors; stopping"
                    ) from exc
                continue

            if not include_inactive and not job_is_active(job, now_dt, json_ld):
                skipped_inactive += 1
                logger.info("  skipped inactive vacancy %s", vacancy_id)
                continue

            _save_raw_vacancy(
                paths["vacancies"],
                vacancy_id,
                {
                    "source": SOURCE,
                    "url": url,
                    "fetched_at": row["collected_at"],
                    "job": job,
                    "json_ld": json_ld,
                },
            )

            rows.append(row)
            known_ids.add(vacancy_id)
            collected_this_run += 1
            consecutive_errors = 0
            save_rows(csv_path, rows)
            logger.info(
                "  [%s/%s] %s | %s | %s",
                len(known_ids),
                limit,
                vacancy_id,
                row.get("title"),
                row.get("city"),
            )

        if len(known_ids) < limit:
            logger.warning(
                "Collected %s unique vacancies, fewer than the requested %s.",
                len(known_ids),
                limit,
            )
    finally:
        finished_at = now()
        stats = build_stats(
            rows,
            limit,
            errors,
            started_at,
            finished_at,
            collected_this_run,
            context,
        )
        stats["sitemap_candidates"] = len(sitemap_entries)
        stats["skipped_inactive"] = skipped_inactive
        save_stats(stats_path, stats)
        logger.info(
            "Total=%s unique=%s with_salary=%s without_salary=%s "
            "with_description=%s with_experience=%s with_education=%s "
            "english_mentioned=%s errors=%s",
            stats["total"],
            stats["unique_ids"],
            stats["with_salary"],
            stats["without_salary"],
            stats["with_description"],
            sum(1 for row in rows if str(row.get("experience") or "").strip()),
            stats["with_education"],
            stats["with_english_mentioned"],
            stats["error_count"],
        )
        logger.info("CSV: %s", csv_path)
        logger.info("Stats: %s", stats_path)

    return stats
