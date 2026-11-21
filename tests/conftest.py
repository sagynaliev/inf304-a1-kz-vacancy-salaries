from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from hh_api import HHNotFoundError

FIXTURES_DIR = Path(__file__).parent / "fixtures"
DEFAULT = object()


def load_fixture(name: str) -> Dict[str, Any]:
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as handle:
        return json.load(handle)


DETAIL_FIXTURE = load_fixture("vacancy_detail.json")


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        payload: Any = None,
        headers: Optional[Dict[str, str]] = None,
        text: Optional[str] = None,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = text if text is not None else (
            json.dumps(payload, ensure_ascii=False) if payload is not None else ""
        )

    def json(self) -> Any:
        if isinstance(self._payload, Exception):
            raise self._payload
        if self._payload is None:
            raise ValueError("response has no JSON")
        return self._payload


class FakeSession:
    def __init__(self, responses: Sequence[Any]) -> None:
        self.responses = list(responses)
        self.headers: Dict[str, str] = {}
        self.requests: List[Tuple[str, str, Dict[str, Any]]] = []
        self.posts: List[Tuple[str, Dict[str, Any]]] = []
        self.closed = False

    def _next_response(self) -> Any:
        if not self.responses:
            raise AssertionError("unexpected HTTP request")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response

    def request(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.requests.append((method, url, kwargs))
        return self._next_response()

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.posts.append((url, kwargs))
        return self._next_response()

    def close(self) -> None:
        self.closed = True


def make_item(
    vacancy_id: str,
    name: Optional[str] = None,
    salary: Any = DEFAULT,
    city: str = "Алматы",
) -> Dict[str, Any]:
    if salary is DEFAULT:
        salary = {
            "from": 500000,
            "to": 800000,
            "currency": "KZT",
            "gross": True,
        }
    return {
        "id": str(vacancy_id),
        "name": name or "Vacancy {}".format(vacancy_id),
        "area": {"id": "160", "name": city},
        "salary": salary,
        "experience": {"id": "between1And3", "name": "От 1 до 3 лет"},
        "employer": {"id": "1", "name": "Test Company"},
        "published_at": "2026-11-18T09:00:00+0300",
        "alternate_url": "https://hh.kz/vacancy/{}".format(vacancy_id),
    }


def make_detail(
    vacancy_id: str,
    salary: Any = DEFAULT,
    description: Any = DEFAULT,
) -> Dict[str, Any]:
    detail = copy.deepcopy(DETAIL_FIXTURE)
    detail["id"] = str(vacancy_id)
    detail["name"] = "Vacancy {}".format(vacancy_id)
    detail["alternate_url"] = "https://hh.kz/vacancy/{}".format(vacancy_id)
    detail["url"] = "https://api.hh.ru/vacancies/{}".format(vacancy_id)
    detail["area"]["name"] = "Алматы"
    if salary is not DEFAULT:
        detail["salary"] = salary
    if description is not DEFAULT:
        detail["description"] = description
    return detail


def make_page(
    items: Sequence[Dict[str, Any]],
    pages: int = 1,
    found: Optional[int] = None,
) -> Dict[str, Any]:
    return {
        "items": list(items),
        "pages": pages,
        "found": len(items) if found is None else found,
        "per_page": 100,
        "page": 0,
    }


class FakeHHClient:
    base_url = "https://api.hh.ru"

    def __init__(
        self,
        pages: Dict[str, List[Dict[str, Any]]],
        details: Dict[str, Dict[str, Any]],
        search_errors: Optional[Dict[Tuple[str, int], Exception]] = None,
        detail_errors: Optional[Dict[str, Exception]] = None,
    ) -> None:
        self.pages = pages
        self.details = details
        self.search_errors = search_errors or {}
        self.detail_errors = detail_errors or {}
        self.search_calls: List[Tuple[str, int, Dict[str, Any]]] = []
        self.detail_calls: List[str] = []

    def get_json(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        if path == "/vacancies":
            assert params is not None
            query = str(params["text"])
            page = int(params["page"])
            self.search_calls.append((query, page, dict(params)))
            error = self.search_errors.get((query, page))
            if error is not None:
                raise error
            query_pages = self.pages.get(query, [])
            if page < len(query_pages):
                return query_pages[page]
            return {"items": [], "pages": 0, "found": 0}

        if path.startswith("/vacancies/"):
            vacancy_id = path.rsplit("/", 1)[1]
            self.detail_calls.append(vacancy_id)
            error = self.detail_errors.get(vacancy_id)
            if error is not None:
                raise error
            if vacancy_id not in self.details:
                raise HHNotFoundError("vacancy {} not found".format(vacancy_id))
            return self.details[vacancy_id]

        raise AssertionError("unexpected path {}".format(path))
