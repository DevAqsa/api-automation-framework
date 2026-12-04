from __future__ import annotations

from typing import Any

import requests

from framework.api_client import APIClient


class BaseService:
    """Standard CRUD calls for a REST collection at ``path``."""

    path: str = ""

    def __init__(self, client: APIClient) -> None:
        self.client = client

    def _item(self, item_id: Any) -> str:
        return f"{self.path}/{item_id}"

    def list(self, **params: Any) -> requests.Response:
        return self.client.get(self.path, params={k: v for k, v in params.items() if v is not None})

    def get(self, item_id: Any) -> requests.Response:
        return self.client.get(self._item(item_id))

    def create(self, payload: Any) -> requests.Response:
        return self.client.post(self.path, json=payload)

    def update(self, item_id: Any, payload: Any) -> requests.Response:
        return self.client.put(self._item(item_id), json=payload)

    def patch(self, item_id: Any, payload: Any) -> requests.Response:
        return self.client.patch(self._item(item_id), json=payload)

    def delete(self, item_id: Any) -> requests.Response:
        return self.client.delete(self._item(item_id))
