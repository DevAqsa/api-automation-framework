"""Unit tests for the framework helpers themselves (no HTTP)."""

import pytest

from framework.api_client import _mask
from framework.assertions import get_path
from framework.config import load_config
from framework.schema_validator import schema_errors


def test_get_path_resolves_nested_keys_and_indexes():
    data = {"data": [{"id": 7, "tags": ["a", "b"]}]}
    assert get_path(data, "data.0.id") == 7
    assert get_path(data, "data.0.tags.1") == "b"


def test_get_path_missing_raises_or_returns_default():
    with pytest.raises(KeyError):
        get_path({"a": 1}, "b")
    assert get_path({"a": 1}, "a.b.c", default=None) is None


def test_secrets_are_masked_in_logs():
    masked = _mask({"username": "admin", "password": "x", "nested": [{"access_token": "y"}]})
    assert masked == {"username": "admin", "password": "***", "nested": [{"access_token": "***"}]}


def test_schema_errors_are_readable():
    errors = schema_errors({"id": "1", "name": "x"}, "user")
    assert any(e.startswith("id:") for e in errors)
    assert any("'email' is a required property" in e for e in errors)


def test_env_vars_override_config(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://qa.example.com/api/")
    monkeypatch.setenv("API_SLA_MS", "250")
    cfg = load_config("local")
    assert cfg.base_url == "https://qa.example.com/api"
    assert cfg.sla_ms == 250
    assert cfg.start_mock_server is False


def test_unknown_env_is_rejected():
    with pytest.raises(ValueError, match="Unknown environment"):
        load_config("nope")
