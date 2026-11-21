from __future__ import annotations

import argparse
import logging
import math
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence
from urllib.parse import quote

from config import DEFAULT_USER_AGENT, clean_queries, utc_now_iso
from hh_api import (
    API_BASE_URL,
    HHClient,
    HHApiError,
    HHAuthError,
    HHCaptchaError,
    HHNetworkError,
    HHNotFoundError,
    fetch_application_token,
)
from hh_rss import RSS_BASE_URL, collect_rss_vacancies
from rabota_kz import RABOTA_BASE_URL, collect_rabota_kz
from storage import (
    build_stats,
    ensure_data_dirs,
    load_rows,
    save_queries_meta,
    save_raw_search,
    save_raw_vacancy,
    save_rows,
    save_stats,
)

LOGGER = logging.getLogger("vacancy_collector")

MAX_RESULTS_PER_QUERY = 2000


def _clean_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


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


def _salary_value(value: Any) -> Optional[float]:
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


def merge_vacancy(
    search_item: Dict[str, Any], detail: Dict[str, Any]
) -> Dict[str, Any]:
    merged = dict(search_item or {})
    for key, value in (detail or {}).items():
        if value is not None:
            merged[key] = value
    return merged


def extract_vacancy(
    vacancy: Dict[str, Any],
    source_query: str,
    collected_at: str,
) -> Dict[str, Any]:
    vacancy_id = _clean_text(vacancy.get("id"))
    if not vacancy_id:
        raise ValueError("vacancy has no id")

    salary = vacancy.get("salary") if isinstance(vacancy.get("salary"), dict) else {}
    area = vacancy.get("area") if isinstance(vacancy.get("area"), dict) else {}
    employer = (
        vacancy.get("employer") if isinstance(vacancy.get("employer"), dict) else {}
    )
    experience = (
        vacancy.get("experience")
        if isinstance(vacancy.get("experience"), dict)
        else {}
    )
    employment = (
        vacancy.get("employment")
        if isinstance(vacancy.get("employment"), dict)
        else {}
    )
    schedule = (
        vacancy.get("schedule") if isinstance(vacancy.get("schedule"), dict) else {}
    )

    gross = salary.get("gross")
    if not isinstance(gross, bool):
        gross = None

    return {
        "vacancy_id": vacancy_id,
        "source": "hh_api",
        "title": _clean_text(vacancy.get("name")),
        "employer": _clean_text(employer.get("name")),
        "city": _clean_text(area.get("name")),
        "area_id": _clean_text(area.get("id")),
        "salary_from": _salary_value(salary.get("from")),
        "salary_to": _salary_value(salary.get("to")),
        "currency": _clean_text(salary.get("currency")),
        "salary_gross": gross,
        "salary_text": None,
        "experience": _clean_text(experience.get("name")),
        "experience_id": _clean_text(experience.get("id")),
        "employment": _clean_text(employment.get("name")),
        "schedule": _clean_text(schedule.get("name")),
        "work_format": _join_names(vacancy.get("work_format")),
        "professional_roles": _join_names(vacancy.get("professional_roles")),
        "key_skills": _join_names(vacancy.get("key_skills")),
        "published_at": _clean_text(vacancy.get("published_at")),
        "created_at": _clean_text(vacancy.get("created_at")),
        "description": _clean_text(vacancy.get("description")),
        "description_snippet": None,
        "education_level": None,
        "education_evidence": None,
        "english_mentioned": None,
        "english_level": None,
        "english_evidence": None,
        "url": _clean_text(vacancy.get("alternate_url"))
        or _clean_text(vacancy.get("url")),
        "source_query": source_query,
        "collected_at": collected_at,
    }


def _search_params(
    query: str, area: int, per_page: int, page: int
) -> Dict[str, str]:
    return {
        "text": query,
        "area": str(area),
        "host": "hh.kz",
        "search_field": "name",
        "order_by": "publication_time",
        "per_page": str(per_page),
        "page": str(page),
    }


def collect_vacancies(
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
    if not 1 <= per_page <= 100:
        raise ValueError("per_page must be between 1 and 100")
    if max_pages < 1:
        raise ValueError("max_pages must be >= 1")

    query_list = clean_queries(queries)

    effective_max_pages = max(
        1, min(int(max_pages), MAX_RESULTS_PER_QUERY // per_page)
    )
    paths = ensure_data_dirs(Path(data_dir))
    csv_path = paths["csv"]
    stats_path = paths["stats"]

    rows = load_rows(csv_path)
    known_ids = {str(row["vacancy_id"]) for row in rows}
    rss_rows = sum(
        1 for row in rows if str(row.get("source") or "").strip() == "hh_rss"
    )
    if rss_rows:
        logger.warning(
            "%s existing rows came from the RSS fallback and have no full "
            "descriptions or experience. Use a fresh CSV with --source api "
            "if you need complete API data.",
            rss_rows,
        )
    attempted_ids = set()
    errors: List[Dict[str, Any]] = []
    collected_this_run = 0
    started_at = now()

    context = {
        "area": area,
        "queries": query_list,
        "per_page": per_page,
        "max_pages": effective_max_pages,
        "search_field": "name",
        "order_by": "publication_time",
        "api_base_url": getattr(client, "base_url", API_BASE_URL),
    }

    save_queries_meta(
        paths["search"], query_list, area, per_page, effective_max_pages
    )

    logger.info(
        "Target: %s unique vacancies; already collected: %s; queries: %s",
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

    theoretical_capacity = len(query_list) * min(
        MAX_RESULTS_PER_QUERY, per_page * effective_max_pages
    )
    if limit > theoretical_capacity:
        logger.warning(
            "Requested %s vacancies, but %s queries can return at most %s results "
            "with the current settings.",
            limit,
            len(query_list),
            theoretical_capacity,
        )

    try:
        for query_index, query in enumerate(query_list, start=1):
            if len(known_ids) >= limit:
                break

            remaining_queries = len(query_list) - query_index + 1
            remaining_target = limit - len(known_ids)
            quota = int(math.ceil(remaining_target / remaining_queries))
            query_new = 0
            page = 0

            logger.info(
                "Query %s/%s '%s': quota %s",
                query_index,
                len(query_list),
                query,
                quota,
            )

            while (
                page < effective_max_pages
                and len(known_ids) < limit
                and query_new < quota
            ):
                params = _search_params(query, area, per_page, page)
                try:
                    page_payload = client.get_json("/vacancies", params=params)
                except HHAuthError as exc:
                    errors.append(
                        {
                            "stage": "search",
                            "query": query,
                            "page": page,
                            "error": str(exc),
                        }
                    )
                    raise
                except HHApiError as exc:
                    errors.append(
                        {
                            "stage": "search",
                            "query": query,
                            "page": page,
                            "error": str(exc),
                        }
                    )
                    logger.error("Search failed for '%s': %s", query, exc)
                    break

                save_raw_search(paths["search"], query_index, page, page_payload)

                items = page_payload.get("items") or []
                total_pages = int(page_payload.get("pages") or 0)
                logger.info(
                    "  page %s: found=%s pages=%s items=%s",
                    page,
                    page_payload.get("found"),
                    total_pages,
                    len(items),
                )
                if not items:
                    break

                for item in items:
                    if len(known_ids) >= limit or query_new >= quota:
                        break

                    vacancy_id = _clean_text(
                        item.get("id") if isinstance(item, dict) else None
                    )
                    if not vacancy_id:
                        errors.append(
                            {
                                "stage": "search_item",
                                "query": query,
                                "page": page,
                                "error": "search item has no id",
                            }
                        )
                        continue
                    if vacancy_id in known_ids or vacancy_id in attempted_ids:
                        continue
                    attempted_ids.add(vacancy_id)

                    try:
                        detail = client.get_json(
                            "/vacancies/{}".format(quote(vacancy_id, safe=""))
                        )
                    except HHNotFoundError as exc:
                        errors.append(
                            {
                                "stage": "detail",
                                "vacancy_id": vacancy_id,
                                "error": str(exc),
                            }
                        )
                        logger.warning(
                            "Vacancy %s is unavailable: %s", vacancy_id, exc
                        )
                        continue
                    except HHAuthError as exc:
                        errors.append(
                            {
                                "stage": "detail",
                                "vacancy_id": vacancy_id,
                                "error": str(exc),
                            }
                        )
                        raise
                    except HHApiError as exc:
                        errors.append(
                            {
                                "stage": "detail",
                                "vacancy_id": vacancy_id,
                                "error": str(exc),
                            }
                        )
                        logger.warning(
                            "Could not load vacancy %s: %s", vacancy_id, exc
                        )
                        continue

                    save_raw_vacancy(paths["vacancies"], vacancy_id, detail)

                    try:
                        row = extract_vacancy(
                            merge_vacancy(item, detail), query, now()
                        )
                    except (TypeError, ValueError) as exc:
                        errors.append(
                            {
                                "stage": "extract",
                                "vacancy_id": vacancy_id,
                                "error": str(exc),
                            }
                        )
                        logger.warning(
                            "Could not extract vacancy %s: %s", vacancy_id, exc
                        )
                        continue

                    rows.append(row)
                    known_ids.add(vacancy_id)
                    known_ids.add(str(row["vacancy_id"]))
                    query_new += 1
                    collected_this_run += 1
                    save_rows(csv_path, rows)

                    logger.info(
                        "  [%s/%s] %s | %s | %s",
                        len(known_ids),
                        limit,
                        row.get("vacancy_id"),
                        row.get("title"),
                        row.get("city"),
                    )

                page += 1
                if total_pages > 0 and page >= total_pages:
                    break
                if total_pages <= 0 and len(items) < per_page:
                    break

            logger.info(
                "Query '%s' finished: %s new vacancies this run",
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
            "cities=%s descriptions=%s errors=%s",
            stats["total"],
            stats["unique_ids"],
            stats["with_salary"],
            stats["without_salary"],
            stats["city_count"],
            stats["with_description"],
            stats["error_count"],
        )
        logger.info("CSV: %s", csv_path)
        logger.info("Stats: %s", stats_path)

    if stats["total"] < limit:
        logger.warning(
            "Collected %s unique vacancies, fewer than the requested %s. "
            "The queries may be exhausted for area %s.",
            stats["total"],
            limit,
            area,
        )

    return stats


def build_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Collect Kazakhstan vacancy data from HeadHunter API/RSS or rabota.kz."
        )
    )
    parser.add_argument(
        "--source",
        choices=["api", "rss", "rabota_kz"],
        default="api",
        help=(
            "api = official HeadHunter API (requires a token); "
            "rss = official hh.kz RSS fallback; "
            "rabota_kz = public rabota.kz sitemap and vacancy pages"
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="target number of unique vacancies in the dataset (default: 50)",
    )
    parser.add_argument(
        "--include-inactive",
        action="store_true",
        help="keep still-public archived rabota.kz listings for historical analysis",
    )
    parser.add_argument(
        "--queries",
        nargs="+",
        default=None,
        help="search queries; defaults to a diverse list of professions",
    )
    parser.add_argument(
        "--area", type=int, default=40, help="HeadHunter area id (40 = Kazakhstan)"
    )
    parser.add_argument(
        "--per-page",
        type=int,
        default=100,
        help="results per API page, 1..100 (default: 100)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=20,
        help="max pages per query, API depth is 2000 results (default: 20)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="directory for raw API responses and processed CSV (default: data)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="logging level (default: INFO)",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.include_inactive and args.source != "rabota_kz":
        LOGGER.error("--include-inactive requires --source rabota_kz")
        return 2
    build_logging(args.log_level)

    if args.limit < 0:
        LOGGER.error("--limit must be >= 0")
        return 1
    if not 1 <= args.per_page <= 100:
        LOGGER.error("--per-page must be between 1 and 100")
        return 1
    if args.max_pages < 1:
        LOGGER.error("--max-pages must be >= 1")
        return 1

    user_agent = os.environ.get("HH_USER_AGENT", "").strip()
    if not user_agent:
        user_agent = DEFAULT_USER_AGENT
        LOGGER.warning(
            "HH_USER_AGENT is not set. Set an application name and a contact "
            "email in the User-Agent header."
        )

    client: Optional[HHClient] = None
    try:
        if args.source == "rss":
            LOGGER.warning(
                "Using the official hh.kz RSS fallback. RSS has no full vacancy "
                "descriptions and no experience field; rows are marked source=hh_rss."
            )
            client = HHClient(user_agent=user_agent, base_url=RSS_BASE_URL)
            stats = collect_rss_vacancies(
                client=client,
                limit=args.limit,
                queries=args.queries,
                area=args.area,
                per_page=args.per_page,
                max_pages=args.max_pages,
                data_dir=args.data_dir,
            )
        elif args.source == "rabota_kz":
            LOGGER.info(
                "Using the public rabota.kz sitemap and vacancy pages; "
                "full descriptions are available, rows are marked source=rabota_kz."
            )
            client = HHClient(
                user_agent=user_agent,
                base_url=RABOTA_BASE_URL,
                service_name="rabota.kz",
            )
            stats = collect_rabota_kz(
                client=client,
                limit=args.limit,
                data_dir=args.data_dir,
                include_inactive=args.include_inactive,
            )
        else:
            access_token = os.environ.get("HH_ACCESS_TOKEN", "").strip() or None
            client_id = os.environ.get("HH_CLIENT_ID", "").strip()
            client_secret = os.environ.get("HH_CLIENT_SECRET", "").strip()

            if not access_token and client_id and client_secret:
                LOGGER.info("Requesting a HeadHunter application token")
                access_token = fetch_application_token(
                    client_id=client_id,
                    client_secret=client_secret,
                    user_agent=user_agent,
                )

            if not access_token:
                LOGGER.warning(
                    "No HH credentials found. Trying anonymous access; HeadHunter "
                    "may answer 403 because vacancy search requires authorization. "
                    "Use --source rss for the official RSS fallback."
                )

            client = HHClient(user_agent=user_agent, access_token=access_token)
            stats = collect_vacancies(
                client=client,
                limit=args.limit,
                queries=args.queries,
                area=args.area,
                per_page=args.per_page,
                max_pages=args.max_pages,
                data_dir=args.data_dir,
            )
    except HHCaptchaError as exc:
        LOGGER.error("CAPTCHA required: %s", exc)
        return 2
    except HHAuthError as exc:
        LOGGER.error("Access denied: %s", exc)
        if args.source == "api":
            LOGGER.error(
                "Set HH_ACCESS_TOKEN or HH_CLIENT_ID/HH_CLIENT_SECRET. "
                "See README.md, section 'API HeadHunter'."
            )
        return 2
    except HHNetworkError as exc:
        LOGGER.error("Network or server error: %s", exc)
        return 3
    except HHApiError as exc:
        LOGGER.error("Source error: %s", exc)
        return 3
    except KeyboardInterrupt:
        LOGGER.warning("Collection interrupted. Collected data is saved.")
        return 130
    finally:
        if client is not None:
            client.close()

    if stats["total"] < args.limit:
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
