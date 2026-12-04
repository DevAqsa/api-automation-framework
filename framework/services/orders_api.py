from __future__ import annotations

from typing import Any

import requests

from framework.services.base import BaseService


class OrdersAPI(BaseService):
    path = "/orders"

    def cancel(self, order_id: Any) -> requests.Response:
        return self.client.post(f"{self._item(order_id)}/cancel")
