from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Sequence

DEFAULT_QUERIES = [
    "python",
    "аналитик",
    "менеджер",
    "бухгалтер",
    "инженер",
    "учитель",
    "врач",
    "продавец",
    "юрист",
    "маркетолог",
    "дизайнер",
    "водитель",
    "переводчик",
    "преподаватель английского",
    "HR",
]

DEFAULT_USER_AGENT = "INF304-A1-VacancyCollector/1.0"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_queries(queries: Optional[Sequence[str]] = None) -> List[str]:
    query_list: List[str] = []
    seen = set()
    source = DEFAULT_QUERIES if queries is None else queries
    for raw_query in source:
        query = str(raw_query).strip()
        if query and query.lower() not in seen:
            query_list.append(query)
            seen.add(query.lower())
    if not query_list:
        raise ValueError("at least one search query is required")
    return query_list
