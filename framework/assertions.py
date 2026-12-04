"""Fluent, readable assertions for HTTP responses.

    expect(resp).status(201).json_schema("user").field("name", "Ana").faster_than(500)

Every failure message includes the method, URL, status and (truncated) body so a
failing test explains itself without re-running it.
"""

from __future__ import annotations

from typing import Any, Callable

import requests

from framework.schema_validator import validate_schema

_MISSING = object()  # "no expected value given" / "raise if path missing"
_MISSING_SENTINEL = object()  # returned by get_path when a path is absent


def get_path(data: Any, path: str, default: Any = _MISSING) -> Any:
    """Resolve a dotted path such as ``data.0.email`` inside parsed JSON."""
    current = data
    for part in path.split(".") if path else []:
        try:
            if isinstance(current, list):
                current = current[int(part)]
            else:
                current = current[part]
        except (KeyError, IndexError, ValueError, TypeError):
            if default is _MISSING:
                raise KeyError(f"Path '{path}' not found (failed at '{part}')") from None
            return default
    return current


class ResponseAssert:
    def __init__(self, response: requests.Response) -> None:
        self.response = response

    # ---- helpers ----------------------------------------------------------
    @property
    def json(self) -> Any:
        try:
            return self.response.json()
        except ValueError:
            self._fail("Response body is not valid JSON")

    def _fail(self, message: str) -> None:
        req = self.response.request
        body = self.response.text[:1000]
        raise AssertionError(
            f"{message}\n  Request : {req.method} {req.url}\n"
            f"  Status  : {self.response.status_code}\n  Body    : {body}"
        )

    # ---- status / headers -------------------------------------------------
    def status(self, expected: int) -> "ResponseAssert":
        if self.response.status_code != expected:
            self._fail(f"Expected status {expected}, got {self.response.status_code}")
        return self

    def status_in(self, *expected: int) -> "ResponseAssert":
        if self.response.status_code not in expected:
            self._fail(f"Expected status in {expected}, got {self.response.status_code}")
        return self

    def header(self, name: str, contains: str | None = None) -> "ResponseAssert":
        value = self.response.headers.get(name)
        if value is None:
            self._fail(f"Header '{name}' is missing")
        if contains is not None and contains.lower() not in value.lower():
            self._fail(f"Header '{name}'='{value}' does not contain '{contains}'")
        return self

    def is_json(self) -> "ResponseAssert":
        return self.header("Content-Type", "application/json")

    def empty_body(self) -> "ResponseAssert":
        if self.response.content:
            self._fail("Expected an empty body")
        return self

    # ---- body -------------------------------------------------------------
    def json_schema(self, schema_name: str) -> "ResponseAssert":
        try:
            validate_schema(self.json, schema_name)
        except AssertionError as exc:
            self._fail(str(exc))
        return self

    def field(self, path: str, expected: Any = _MISSING) -> "ResponseAssert":
        """Assert a field exists, and optionally that it equals ``expected``."""
        try:
            actual = get_path(self.json, path)
        except KeyError as exc:
            self._fail(str(exc))
        if expected is not _MISSING and actual != expected:
            self._fail(f"Field '{path}' expected {expected!r}, got {actual!r}")
        return self

    def field_absent(self, path: str) -> "ResponseAssert":
        if get_path(self.json, path, default=_MISSING_SENTINEL) is not _MISSING_SENTINEL:
            self._fail(f"Field '{path}' should not be present")
        return self

    def field_matches(self, path: str, predicate: Callable[[Any], bool], description: str = "") -> "ResponseAssert":
        actual = get_path(self.json, path)
        if not predicate(actual):
            self._fail(f"Field '{path}'={actual!r} failed check {description or predicate}")
        return self

    def contains(self, subset: dict[str, Any]) -> "ResponseAssert":
        """Assert every key/value in ``subset`` is present in the top-level JSON object."""
        body = self.json
        diffs = {k: (v, body.get(k, "<missing>")) for k, v in subset.items() if body.get(k, _MISSING) != v}
        if diffs:
            detail = ", ".join(f"{k}: expected {e!r} got {a!r}" for k, (e, a) in diffs.items())
            self._fail(f"Body mismatch -> {detail}")
        return self

    def length(self, path: str, expected: int) -> "ResponseAssert":
        actual = len(get_path(self.json, path))
        if actual != expected:
            self._fail(f"Expected '{path}' to have {expected} items, got {actual}")
        return self

    def error_code(self, code: str) -> "ResponseAssert":
        return self.field("error.code", code)

    # ---- performance ------------------------------------------------------
    def faster_than(self, max_ms: float) -> "ResponseAssert":
        elapsed = getattr(self.response, "elapsed_ms", self.response.elapsed.total_seconds() * 1000)
        if elapsed > max_ms:
            self._fail(f"Response took {elapsed:.0f} ms, limit is {max_ms} ms")
        return self


def expect(response: requests.Response) -> ResponseAssert:
    return ResponseAssert(response)
