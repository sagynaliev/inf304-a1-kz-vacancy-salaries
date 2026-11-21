from __future__ import annotations

import requests
import pytest

from conftest import FakeResponse, FakeSession
from hh_api import (
    HHApiError,
    HHAuthError,
    HHCaptchaError,
    HHClient,
    HHNetworkError,
    HHNotFoundError,
    fetch_application_token,
)


def make_client(session, **kwargs):
    defaults = {
        "user_agent": "INF304-Test/1.0 (test@example.com)",
        "session": session,
        "min_interval": 0.0,
        "sleep": lambda seconds: None,
    }
    defaults.update(kwargs)
    return HHClient(**defaults)


def test_get_json_sends_headers_and_token():
    session = FakeSession([FakeResponse(200, {"ok": True})])
    client = make_client(session, access_token="secret-token")

    payload = client.get_json("/vacancies", {"page": 0})

    assert payload == {"ok": True}
    assert len(session.requests) == 1
    method, url, kwargs = session.requests[0]
    assert method == "GET"
    assert url == "https://api.hh.ru/vacancies"
    assert kwargs["params"] == {"page": 0}
    assert kwargs["headers"]["Authorization"] == "Bearer secret-token"
    assert session.headers["User-Agent"] == "INF304-Test/1.0 (test@example.com)"
    assert session.headers["HH-User-Agent"] == "INF304-Test/1.0 (test@example.com)"


def test_anonymous_client_has_no_authorization_header():
    session = FakeSession([FakeResponse(200, {"ok": True})])
    client = make_client(session)

    client.get_json("/dictionaries")

    assert "Authorization" not in session.requests[0][2]["headers"]


def test_403_forbidden_is_not_retried():
    session = FakeSession(
        [
            FakeResponse(
                403,
                {
                    "errors": [{"type": "forbidden"}],
                    "request_id": "req-403",
                },
            )
        ]
    )
    client = make_client(session)

    with pytest.raises(HHAuthError) as exc_info:
        client.get_json("/vacancies")

    assert len(session.requests) == 1
    assert "authorized application" in str(exc_info.value)
    assert "req-403" in str(exc_info.value)


def test_403_captcha_raises_captcha_error_without_retry():
    session = FakeSession(
        [
            FakeResponse(
                403,
                {"errors": [{"type": "captcha", "captcha_url": "https://hh.ru/captcha"}]},
            )
        ]
    )
    client = make_client(session)

    with pytest.raises(HHCaptchaError):
        client.get_json("/vacancies")

    assert len(session.requests) == 1


def test_404_raises_not_found():
    session = FakeSession(
        [FakeResponse(404, {"errors": [{"type": "not_found"}]})]
    )
    client = make_client(session)

    with pytest.raises(HHNotFoundError):
        client.get_json("/vacancies/123")

    assert len(session.requests) == 1


def test_429_respects_retry_after():
    session = FakeSession(
        [
            FakeResponse(429, {"errors": []}, headers={"Retry-After": "2"}),
            FakeResponse(200, {"ok": True}),
        ]
    )
    sleeps = []
    client = make_client(session, sleep=sleeps.append, backoff_base=2.0)

    payload = client.get_json("/vacancies")

    assert payload == {"ok": True}
    assert len(session.requests) == 2
    assert sleeps[0] == pytest.approx(2.0)


def test_timeout_is_retried_then_succeeds():
    session = FakeSession([requests.Timeout("timed out"), FakeResponse(200, {"ok": True})])
    sleeps = []
    client = make_client(session, sleep=sleeps.append)

    payload = client.get_json("/vacancies")

    assert payload == {"ok": True}
    assert len(session.requests) == 2
    assert sleeps == [pytest.approx(1.0)]


def test_connection_error_exhausts_attempts():
    session = FakeSession(
        [
            requests.ConnectionError("down"),
            requests.ConnectionError("down"),
            requests.ConnectionError("down"),
        ]
    )
    client = make_client(session, max_attempts=3)

    with pytest.raises(HHNetworkError):
        client.get_json("/vacancies")

    assert len(session.requests) == 3


def test_server_errors_are_retried_and_then_raised():
    session = FakeSession(
        [
            FakeResponse(503, {"errors": []}),
            FakeResponse(502, {"errors": []}),
            FakeResponse(500, {"errors": []}),
        ]
    )
    sleeps = []
    client = make_client(session, max_attempts=3, sleep=sleeps.append)

    with pytest.raises(HHNetworkError):
        client.get_json("/vacancies")

    assert len(session.requests) == 3
    assert len(sleeps) == 2


def test_min_interval_between_requests():
    session = FakeSession(
        [FakeResponse(200, {"ok": 1}), FakeResponse(200, {"ok": 2})]
    )
    clock_values = iter([100.0, 100.2, 100.2])
    sleeps = []
    client = make_client(
        session,
        min_interval=1.0,
        sleep=sleeps.append,
        clock=lambda: next(clock_values),
    )

    client.get_json("/vacancies")
    client.get_json("/vacancies")

    assert sleeps == [pytest.approx(0.8)]


def test_get_text_returns_xml_body():
    session = FakeSession(
        [FakeResponse(200, None, text="<?xml version='1.0'?><rss></rss>")]
    )
    client = make_client(session, base_url="https://hh.kz")

    text = client.get_text("/search/vacancy/rss", {"text": "python"})

    assert text.startswith("<?xml")
    assert session.requests[0][1] == "https://hh.kz/search/vacancy/rss"


def test_non_json_200_raises_api_error():
    session = FakeSession([FakeResponse(200, None)])
    client = make_client(session)

    with pytest.raises(HHApiError):
        client.get_json("/vacancies")


def test_client_close_closes_session():
    session = FakeSession([])
    client = make_client(session)

    client.close()

    assert session.closed is True


def test_fetch_application_token_success():
    session = FakeSession([FakeResponse(200, {"access_token": "app-token"})])

    token = fetch_application_token(
        client_id="client-id",
        client_secret="client-secret",
        user_agent="INF304-Test/1.0 (test@example.com)",
        session=session,
    )

    assert token == "app-token"
    assert len(session.posts) == 1
    url, kwargs = session.posts[0]
    assert url == "https://api.hh.ru/token"
    assert kwargs["data"] == {
        "grant_type": "client_credentials",
        "client_id": "client-id",
        "client_secret": "client-secret",
    }
    assert kwargs["headers"]["HH-User-Agent"] == "INF304-Test/1.0 (test@example.com)"


def test_fetch_application_token_rejects_bad_credentials():
    session = FakeSession(
        [FakeResponse(400, {"errors": [{"type": "invalid_client"}]})]
    )

    with pytest.raises(HHAuthError):
        fetch_application_token(
            client_id="bad",
            client_secret="bad",
            user_agent="INF304-Test/1.0 (test@example.com)",
            session=session,
        )


def test_fetch_application_token_requires_credentials():
    with pytest.raises(ValueError):
        fetch_application_token("", "", "INF304-Test/1.0")
