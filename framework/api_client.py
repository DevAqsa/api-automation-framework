"""Thin wrapper around ``requests.Session`` with base URL, auth, retries, timing and logging."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("api")

_SENSITIVE_KEYS = {"password", "access_token", "authorization", "token"}


def _mask(value: Any) -> Any:
    """Hide secrets before anything is written to the logs or the report."""
    if isinstance(value, dict):
        return {k: ("***" if k.lower() in _SENSITIVE_KEYS else _mask(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask(v) for v in value]
    return value


def _pretty(body: Any, limit: int = 2000) -> str:
    try:
        text = json.dumps(_mask(body), indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(body)
    return text if len(text) <= limit else text[:limit] + "... (truncated)"


class APIClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 10,
        retries: int = 2,
        verify_ssl: bool = True,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.verify = verify_ssl
        self.session.headers.update({"Accept": "application/json", **(default_headers or {})})

        # Retry only on gateway-type failures and connection errors, never on 4xx/500.
        retry = Retry(
            total=retries,
            backoff_factor=0.3,
            status_forcelist=(502, 503, 504),
            allowed_methods=frozenset({"GET", "PUT", "DELETE", "HEAD", "OPTIONS"}),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    # ---- auth -------------------------------------------------------------
    def set_token(self, token: str) -> None:
        self.session.headers["Authorization"] = f"Bearer {token}"

    def clear_token(self) -> None:
        self.session.headers.pop("Authorization", None)

    # ---- requests ---------------------------------------------------------
    def request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = path if path.startswith("http") else f"{self.base_url}/{path.lstrip('/')}"
        kwargs.setdefault("timeout", self.timeout)

        log.info("--> %s %s", method.upper(), url)
        if kwargs.get("params"):
            log.info("    params: %s", kwargs["params"])
        if "json" in kwargs:
            log.info("    body: %s", _pretty(kwargs["json"]))

        start = time.perf_counter()
        response = self.session.request(method, url, **kwargs)
        response.elapsed_ms = (time.perf_counter() - start) * 1000  # type: ignore[attr-defined]

        log.info("<-- %s %s (%.0f ms)", response.status_code, response.reason, response.elapsed_ms)
        if response.content:
            try:
                log.info("    body: %s", _pretty(response.json()))
            except ValueError:
                log.info("    body: %s", response.text[:2000])
        return response

    def get(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> requests.Response:
        return self.request("DELETE", path, **kwargs)

    def close(self) -> None:
        self.session.close()
