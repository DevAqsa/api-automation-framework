from __future__ import annotations

import requests

from framework.services.base import BaseService


class AuthAPI(BaseService):
    path = "/auth"

    def login(self, username: str | None, password: str | None) -> requests.Response:
        payload = {k: v for k, v in {"username": username, "password": password}.items() if v is not None}
        return self.client.post(f"{self.path}/login", json=payload)

    def get_token(self, username: str, password: str) -> str:
        response = self.login(username, password)
        if response.status_code != 200:
            raise RuntimeError(f"Login failed ({response.status_code}): {response.text}")
        return response.json()["access_token"]

    def me(self) -> requests.Response:
        return self.client.get(f"{self.path}/me")
