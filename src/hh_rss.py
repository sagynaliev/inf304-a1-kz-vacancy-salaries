from __future__ import annotations

import html
import logging
import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from config import clean_queries, utc_now_iso
from hh_api import HHApiError, HHAuthError, HHClient
from storage import (
    build_stats,
    ensure_data_dirs,
    load_rows,
    save_queries_meta,
    save_raw_rss,
    save_rows,
    save_stats,
)

LOGGER = logging.getLogger("rss_collector")

RSS_BASE_URL = "https://hh.kz"
RSS_PATH = "/search/vacancy/rss"
RSS_ITEMS_PER_QUERY = 20

_NUMBER_RE = re.compile(r"\d[\d\s\u00a0\u202f]*(?:[.,]\d+)*")
_CREATED_RE = re.compile(r"\d{2}\.\d{2}\.\d{4}")


def _clean_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _detect_currency(lower_text: str) -> Optional[str]:
    if (
        "₸" in lower_text
        or "тенге" in lower_text
        or re.search(r"\bтг\b", lower_text)
        or "kzt" in lower_text
    ):
        return "KZT"
    if (
        "₽" in lower_text
        or "руб" in lower_text
        or re.search(r"\brur\b", lower_text)
    ):
        return "RUR"
    if "$" in lower_text or "usd" in lower_text or "долл" in lower_text:
        return "USD"
    if "€" in lower_text or "eur" in lower_text or "евро" in lower_text:
        return "EUR"
    return None


def _normalize_number(token: str) -> Optional[float]:
    token = re.sub(r"[\s\u00a0\u202f]", "", token).strip(".,")
    if not token:
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        token = token.replace(".", "")
    elif "," in token and "." in token:
        if token.rfind(",") > token.rfind("."):
            token = token.replace(".", "").replace(",", ".")
        else:
            token = token.replace(",", "")
    elif "," in token:
        head, _, tail = token.rpartition(",")
        if len(tail) == 3:
            token = token.replace(",", "")
        else:
            token = head + "." + tail
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        token = token.replace(".", "")
    try:
        value = float(token)
    except ValueError:
        return None
    return int(value) if value.is_integer() else value


def parse_salary(text: Any) -> Dict[str, Any]:
    raw_text = _clean_text(text)
    if not raw_text:
        return {"from": None, "to": None, "currency": None, "text": None}

    lower = raw_text.lower().replace("\u00a0", " ").replace("\u202f", " ")
    if "не указан" in lower or "договор" in lower:
        return {"from": None, "to": None, "currency": None, "text": raw_text}

    currency = _detect_currency(lower)
    numbers = []
    for match in _NUMBER_RE.finditer(lower):
        value = _normalize_number(match.group(0))
        if value is not None:
            numbers.append(value)

    has_from = bool(re.search(r"\bот\b", lower))
    has_to = bool(re.search(r"\bдо\b", lower))

    salary_from: Optional[float] = None
    salary_to: Optional[float] = None

    if numbers:
        if has_from and has_to and len(numbers) >= 2:
            salary_from, salary_to = numbers[0], numbers[1]
        elif has_to and not has_from:
            salary_to = numbers[0]
        elif has_from and not has_to:
            salary_from = numbers[0]
        elif len(numbers) >= 2:
            salary_from, salary_to = numbers[0], numbers[1]
        else:
            salary_from, salary_to = numbers[0], numbers[0]

    return {
        "from": salary_from,
        "to": salary_to,
        "currency": currency,
        "text": raw_text,
    }


def _html_to_lines(value: Any) -> List[str]:
    text = html.unescape(str(value or ""))
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    lines = []
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines


def _extract_field(lines: Sequence[str], label: str) -> Optional[str]:
    prefix = label.lower()
    for line in lines:
        if line.lower().startswith(prefix):
            value = line[len(label):].lstrip(" :").strip()
            return value or None
    return None


def _extract_vacancy_id(item: Dict[str, Any]) -> Optional[str]:
    for key in ("link", "guid"):
        match = re.search(r"/vacancy/(\d+)", str(item.get(key) or ""))
        if match:
            return match.group(1)
    return None


def _parse_created_at(value: Any) -> Optional[str]:
    match = _CREATED_RE.search(str(value or ""))
    if not match:
        return None
    try:
        parsed = datetime.strptime(match.group(0), "%d.%m.%Y")
    except ValueError:
        return None
    return parsed.date().isoformat()


def parse_rss_page(xml_text: str) -> List[Dict[str, str]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise HHApiError("invalid RSS XML: {}".format(exc)) from exc

    parsed_items = []
    for element in root.iter():
        if _local_name(element.tag) != "item":
            continue
        item: Dict[str, str] = {}
        for child in element:
            item[_local_name(child.tag)] = child.text or ""
        parsed_items.append(item)
    return parsed_items


def extract_rss_vacancy(
    item: Dict[str, Any],
    source_query: str,
    collected_at: str,
) -> Dict[str, Any]:
    vacancy_id = _extract_vacancy_id(item)
    if not vacancy_id:
        raise ValueError("RSS item has no vacancy id")

    description_html = str(item.get("description") or "")
    lines = _html_to_lines(description_html)
    salary = parse_salary(
        _extract_field(lines, "Предполагаемый уровень месячного дохода")
    )

    return {
        "vacancy_id": vacancy_id,
        "source": "hh_rss",
        "title": _clean_text(item.get("title")),
        "employer": _extract_field(lines, "Вакансия компании"),
        "city": _extract_field(lines, "Регион"),
        "area_id": None,
        "salary_from": salary["from"],
        "salary_to": salary["to"],
        "currency": salary["currency"],
        "salary_gross": None,
        "salary_text": salary["text"],
        "experience": None,
        "experience_id": None,
        "employment": None,
        "schedule": None,
        "work_format": "",
        "professional_roles": "",
        "key_skills": "",
        "published_at": _clean_text(item.get("pubDate")),
        "created_at": _parse_created_at(_extract_field(lines, "Создана")),
        "description": None,
        "description_snippet": _clean_text(description_html),
        "education_level": None,
        "education_evidence": None,
        "english_mentioned": None,
        "english_level": None,
        "english_evidence": None,
        "url": _clean_text(item.get("link")) or _clean_text(item.get("guid")),
        "source_query": source_query,
        "collected_at": collected_at,
    }


def collect_rss_vacancies(
    client: HHClient,
    limit: int = 50,
    queries: Optional[Sequence[str]] = None,
    area: int = 40,
    per_page: int = 100,
    max_pages: int = 20,
    data_dir: Path = Path("data"),
    now: Callable[[], str] = utc_now_iso,
    logger: logging.Logger = LOGGER,
) -> Dict[str, Any]:
    if limit < 0:
        raise ValueError("limit must be >= 0")

    query_list = clean_queries(queries)
    paths = ensure_data_dirs(Path(data_dir))
    csv_path = paths["csv"]
    stats_path = paths["stats"]

    rows = load_rows(csv_path)
    known_ids = {str(row["vacancy_id"]) for row in rows}
    errors: List[Dict[str, Any]] = []
    collected_this_run = 0
    started_at = now()

    context = {
        "source": "hh_rss",
        "area": area,
        "queries": query_list,
        "per_page": RSS_ITEMS_PER_QUERY,
        "max_pages": 1,
        "items_per_query": RSS_ITEMS_PER_QUERY,
        "rss_url": RSS_BASE_URL + RSS_PATH,
    }

    save_queries_meta(
        paths["rss"],
        query_list,
        area,
        RSS_ITEMS_PER_QUERY,
        1,
        source="hh_rss",
    )

    logger.info(
        "RSS target: %s unique vacancies; already collected: %s; queries: %s",
        limit,
        len(known_ids),
        len(query_list),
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

    capacity = len(query_list) * RSS_ITEMS_PER_QUERY
    if limit > capacity:
        logger.warning(
            "RSS returns about %s items per query. %s queries can provide at most "
            "about %s candidates before duplicates.",
            RSS_ITEMS_PER_QUERY,
            len(query_list),
            capacity,
        )

    try:
        for query_index, query in enumerate(query_list, start=1):
            if len(known_ids) >= limit:
                break

            remaining_queries = len(query_list) - query_index + 1
            remaining_target = limit - len(known_ids)
            quota = int(math.ceil(remaining_target / remaining_queries))
            query_new = 0

            logger.info(
                "RSS query %s/%s '%s': quota %s",
                query_index,
                len(query_list),
                query,
                quota,
            )

            params = {
                "text": query,
                "area": str(area),
                "search_field": "name",
                "order_by": "publication_time",
            }
            try:
                xml_text = client.get_text(RSS_PATH, params=params)
                save_raw_rss(paths["rss"], query_index, xml_text)
                items = parse_rss_page(xml_text)
            except HHAuthError as exc:
                errors.append(
                    {
                        "stage": "rss",
                        "query": query,
                        "page": 0,
                        "error": str(exc),
                    }
                )
                raise
            except HHApiError as exc:
                errors.append(
                    {
                        "stage": "rss",
                        "query": query,
                        "page": 0,
                        "error": str(exc),
                    }
                )
                logger.error("RSS request failed for '%s': %s", query, exc)
                continue

            logger.info("  RSS items: %s", len(items))

            for item in items:
                if len(known_ids) >= limit or query_new >= quota:
                    break

                try:
                    row = extract_rss_vacancy(item, query, now())
                except (TypeError, ValueError) as exc:
                    errors.append(
                        {
                            "stage": "rss_extract",
                            "query": query,
                            "error": str(exc),
                        }
                    )
                    logger.warning("Could not parse RSS item: %s", exc)
                    continue

                vacancy_id = str(row["vacancy_id"])
                if vacancy_id in known_ids:
                    continue

                rows.append(row)
                known_ids.add(vacancy_id)
                query_new += 1
                collected_this_run += 1
                save_rows(csv_path, rows)

                logger.info(
                    "  [%s/%s] %s | %s | %s",
                    len(known_ids),
                    limit,
                    vacancy_id,
                    row.get("title"),
                    row.get("city"),
                )

            logger.info(
                "RSS query '%s' finished: %s new vacancies this run",
                query,
                query_new,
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
        save_stats(stats_path, stats)
        logger.info(
            "Total=%s unique=%s with_salary=%s without_salary=%s "
            "cities=%s full_descriptions=%s snippets=%s errors=%s",
            stats["total"],
            stats["unique_ids"],
            stats["with_salary"],
            stats["without_salary"],
            stats["city_count"],
            stats["with_description"],
            stats["with_description_snippet"],
            stats["error_count"],
        )
        logger.info("CSV: %s", csv_path)
        logger.info("Stats: %s", stats_path)

    if stats["total"] < limit:
        logger.warning(
            "Collected %s unique vacancies from RSS, fewer than the requested %s.",
            stats["total"],
            limit,
        )

    return stats
