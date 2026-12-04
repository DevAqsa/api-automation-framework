"""Environment configuration.

Values come from ``config/environments.json`` for the selected environment and can be
overridden by environment variables, so secrets never need to live in the repo:

    API_ENV         environment name (default: local)
    API_BASE_URL    overrides base_url
    API_USERNAME    overrides username
    API_PASSWORD    overrides password
    API_TIMEOUT     overrides timeout (seconds)
    API_SLA_MS      overrides sla_ms (max acceptable response time)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT_DIR / "config" / "environments.json"


@dataclass(frozen=True)
class Config:
    env: str
    base_url: str
    start_mock_server: bool = False
    timeout: float = 10
    retries: int = 2
    verify_ssl: bool = True
    username: str = ""
    password: str = ""
    sla_ms: int = 1000

    def with_port(self, port: int) -> "Config":
        """Fill the ``{port}`` placeholder used by the local mock server."""
        return replace(self, base_url=self.base_url.replace("{port}", str(port)))


def load_config(env: str | None = None) -> Config:
    env = env or os.getenv("API_ENV", "local")
    data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    if env not in data:
        raise ValueError(f"Unknown environment '{env}'. Available: {', '.join(data)}")

    values = dict(data[env])
    overrides = {
        "base_url": os.getenv("API_BASE_URL"),
        "username": os.getenv("API_USERNAME"),
        "password": os.getenv("API_PASSWORD"),
        "timeout": os.getenv("API_TIMEOUT"),
        "sla_ms": os.getenv("API_SLA_MS"),
    }
    for key, value in overrides.items():
        if value:
            values[key] = value
    if os.getenv("API_BASE_URL"):
        # An explicit URL means a real server is already running.
        values["start_mock_server"] = False

    return Config(
        env=env,
        base_url=str(values["base_url"]).rstrip("/"),
        start_mock_server=bool(values.get("start_mock_server", False)),
        timeout=float(values.get("timeout", 10)),
        retries=int(values.get("retries", 2)),
        verify_ssl=bool(values.get("verify_ssl", True)),
        username=str(values.get("username", "")),
        password=str(values.get("password", "")),
        sla_ms=int(values.get("sla_ms", 1000)),
    )
