from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Dict, Optional

import requests

LOGGER = logging.getLogger(__name__)

API_BASE_URL = "https://api.hh.ru"
MIN_REQUEST_INTERVAL = 1.0
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
AUTH_HINT = (
    "HeadHunter API requires an authorized application for vacancy search "
    "since April 2026. Set HH_ACCESS_TOKEN or HH_CLIENT_ID/HH_CLIENT_SECRET. "
    "The collector does not bypass CAPTCHA or access restrictions"
)


class HHApiError(RuntimeError):
    """Base exception for HeadHunter API failures."""


class HHNetworkError(HHApiError):
    """Network failure or retryable server error."""


class HHAuthError(HHApiError):
    """Authorization or access failure."""


class HHCaptchaError(HHAuthError):
    """The API requested CAPTCHA verification."""


class HHNotFoundError(HHApiError):
    """The requested object does not exist."""


class HHClient:
    def __init__(
        self,
        user_agent: str,
        base_url: str = API_BASE_URL,
        access_token: Optional[str] = None,
        service_name: str = "HeadHunter API",
        session: Optional[requests.Session] = None,
        timeout: float = 30.0,
        max_attempts: int = 5,
        backoff_base: float = 2.0,
        max_backoff: float = 60.0,
        min_interval: float = MIN_REQUEST_INTERVAL,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not user_agent or not user_agent.strip():
            raise ValueError("user_agent must not be empty")

        self.base_url = base_url.rstrip("/")
        self.service_name = service_name
        self.timeout = timeout
        self.max_attempts = max(1, int(max_attempts))
        self.backoff_base = max(1.0, float(backoff_base))
        self.max_backoff = max(0.0, float(max_backoff))
        self.min_interval = max(0.0, float(min_interval))
        self._sleep = sleep
        self._clock = clock
        self._last_request_at: Optional[float] = None
        self.access_token = access_token
        self.session = session or requests.Session()
        self.session.headers.update(self._base_headers(user_agent))

    @staticmethod
    def _base_headers(user_agent: str) -> Dict[str, str]:
        return {
            "User-Agent": user_agent,
            "HH-User-Agent": user_agent,
            "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
        }

    def _request_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self.access_token:
            headers["Authorization"] = "Bearer {}".format(self.access_token)
        return headers

    def _wait_for_slot(self) -> None:
        if self._last_request_at is None:
            return
        elapsed = self._clock() - self._last_request_at
        remaining = self.min_interval - elapsed
        if remaining > 0:
            self._sleep(remaining)

    def _request_once(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> requests.Response:
        self._wait_for_slot()
        url = self.base_url + path
        try:
            return self.session.request(
                method,
                url,
                params=params,
                data=data,
                headers=self._request_headers(),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise HHNetworkError(
                "network error while requesting {}: {}".format(url, exc)
            ) from exc
        finally:
            self._last_request_at = self._clock()

    @staticmethod
    def _safe_json(response: requests.Response) -> Optional[Any]:
        try:
            return response.json()
        except ValueError:
            return None

    @staticmethod
    def _error_types(payload: Optional[Any]) -> set:
        if not isinstance(payload, dict):
            return set()
        errors = payload.get("errors")
        if not isinstance(errors, list):
            return set()
        return {
            str(error.get("type"))
            for error in errors
            if isinstance(error, dict) and error.get("type")
        }

    @staticmethod
    def _request_id(payload: Optional[Any]) -> Optional[str]:
        if isinstance(payload, dict):
            value = payload.get("request_id")
            if value:
                return str(value)
        return None

    def _auth_error_message(
        self, response: requests.Response, payload: Optional[Any]
    ) -> str:
        types = self._error_types(payload)
        request_id = self._request_id(payload)
        parts = [
            "HTTP {} from {}".format(response.status_code, self.service_name)
        ]
        if "oauth" in types:
            parts.append(
                "access token is invalid, expired, or revoked; update HH_ACCESS_TOKEN"
            )
        elif self.service_name == "HeadHunter API":
            parts.append(AUTH_HINT)
        else:
            parts.append(
                "access denied by the source; the collector does not bypass "
                "restrictions"
            )
        if request_id:
            parts.append("request_id={}".format(request_id))
        return ". ".join(parts)

    def _retry_delay(
        self, attempt: int, response: Optional[requests.Response] = None
    ) -> float:
        retry_after: Optional[float] = None
        if response is not None:
            raw_value = response.headers.get("Retry-After")
            if raw_value:
                try:
                    retry_after = float(raw_value)
                except (TypeError, ValueError):
                    try:
                        parsed = parsedate_to_datetime(raw_value)
                        if parsed.tzinfo is None:
                            parsed = parsed.replace(tzinfo=timezone.utc)
                        delta = parsed - datetime.now(timezone.utc)
                        retry_after = max(0.0, delta.total_seconds())
                    except (TypeError, ValueError, OverflowError):
                        retry_after = None

        backoff = min(self.max_backoff, self.backoff_base ** (attempt - 1))
        return max(retry_after or 0.0, backoff)

    def _execute(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> requests.Response:
        last_error = "unknown error"

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = self._request_once("GET", path, params=params)
            except HHNetworkError as exc:
                last_error = str(exc)
                if attempt >= self.max_attempts:
                    raise
                delay = self._retry_delay(attempt)
                LOGGER.warning(
                    "Network error (attempt %s/%s): %s. Retrying in %.1fs",
                    attempt,
                    self.max_attempts,
                    exc,
                    delay,
                )
                self._sleep(delay)
                continue

            payload = self._safe_json(response)
            status = response.status_code

            if status == 200:
                return response

            if status == 404:
                raise HHNotFoundError(
                    "{} returned 404 for {} (request_id={})".format(
                        self.service_name,
                        path, self._request_id(payload)
                    )
                )

            if status == 403:
                if self._error_types(payload) & {"captcha", "captcha_required"}:
                    raise HHCaptchaError(
                        "{} requested CAPTCHA for {}. The collector does not "
                        "solve or bypass CAPTCHA.".format(self.service_name, path)
                    )
                raise HHAuthError(self._auth_error_message(response, payload))

            if status in RETRYABLE_STATUS_CODES or 500 <= status < 600:
                last_error = "HTTP {} for {}".format(status, path)
                if attempt >= self.max_attempts:
                    raise HHNetworkError(
                        "{} after {} attempts".format(last_error, self.max_attempts)
                    )
                delay = self._retry_delay(attempt, response)
                LOGGER.warning(
                    "%s (attempt %s/%s). Retrying in %.1fs",
                    last_error,
                    attempt,
                    self.max_attempts,
                    delay,
                )
                self._sleep(delay)
                continue

            if 400 <= status < 500:
                raise HHApiError(
                    "HTTP {} for {}: {} (request_id={})".format(
                        status,
                        path,
                        payload,
                        self._request_id(payload),
                    )
                )

            raise HHApiError(
                "unexpected HTTP {} for {} (request_id={})".format(
                    status, path, self._request_id(payload)
                )
            )

        raise HHNetworkError(last_error)

    def get_json(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        response = self._execute(path, params=params)
        payload = self._safe_json(response)
        if not isinstance(payload, dict):
            raise HHApiError(
                "{} returned HTTP 200 with non-JSON body for {}".format(
                    self.service_name, path
                )
            )
        return payload

    def get_text(
        self, path: str, params: Optional[Dict[str, Any]] = None
    ) -> str:
        response = self._execute(path, params=params)
        text = getattr(response, "text", None)
        if text is None:
            raise HHApiError(
                "{} returned HTTP 200 without a text body for {}".format(
                    self.service_name, path
                )
            )
        return str(text)

    def close(self) -> None:
        close_method = getattr(self.session, "close", None)
        if callable(close_method):
            close_method()


def fetch_application_token(
    client_id: str,
    client_secret: str,
    user_agent: str,
    base_url: str = API_BASE_URL,
    session: Optional[requests.Session] = None,
    timeout: float = 30.0,
    max_attempts: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    if not client_id or not client_secret:
        raise ValueError("client_id and client_secret are required")

    http = session or requests.Session()
    headers = {
        "User-Agent": user_agent,
        "HH-User-Agent": user_agent,
        "Accept": "application/json",
    }
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
    }
    url = base_url.rstrip("/") + "/token"

    for attempt in range(1, max(1, int(max_attempts)) + 1):
        try:
            response = http.post(url, data=data, headers=headers, timeout=timeout)
        except requests.RequestException as exc:
            if attempt >= max_attempts:
                raise HHNetworkError(
                    "network error while requesting application token: {}".format(exc)
                ) from exc
            sleep(min(60.0, 2.0 ** (attempt - 1)))
            continue

        payload = HHClient._safe_json(response)

        if response.status_code == 200:
            token = payload.get("access_token") if isinstance(payload, dict) else None
            if not token:
                raise HHAuthError("HH token response does not contain access_token")
            return str(token)

        if response.status_code == 429 or 500 <= response.status_code < 600:
            if attempt >= max_attempts:
                raise HHNetworkError(
                    "token endpoint returned HTTP {} after {} attempts".format(
                        response.status_code, max_attempts
                    )
                )
            sleep(min(60.0, 2.0 ** (attempt - 1)))
            continue

        if response.status_code in {400, 401, 403}:
            raise HHAuthError(
                "application token request failed with HTTP {}: {} (request_id={})".format(
                    response.status_code,
                    payload,
                    HHClient._request_id(payload),
                )
            )

        raise HHApiError(
            "unexpected HTTP {} from token endpoint: {}".format(
                response.status_code, payload
            )
        )

    raise HHNetworkError("could not obtain application token")
