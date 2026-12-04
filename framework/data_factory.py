"""Builders for unique, valid test data. Pass keyword overrides to shape negative cases."""

from __future__ import annotations

import json
import random
import uuid
from typing import Any

from framework.config import ROOT_DIR

_FIRST = ["Ana", "Bilal", "Chen", "Dara", "Eli", "Fatima", "Gus", "Hira", "Ivan", "Jia"]
_LAST = ["Khan", "Lopez", "Mori", "Nash", "Okafor", "Park", "Quinn", "Rossi", "Silva", "Tan"]
_CATEGORIES = ["books", "electronics", "home", "toys"]


def unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


def build_user(**overrides: Any) -> dict[str, Any]:
    first, last = random.choice(_FIRST), random.choice(_LAST)
    user = {
        "name": f"{first} {last}",
        "email": f"{first.lower()}.{last.lower()}.{unique_suffix()}@example.com",
        "role": "customer",
    }
    user.update(overrides)
    return user


def build_product(**overrides: Any) -> dict[str, Any]:
    product = {
        "name": f"Test product {unique_suffix()}",
        "price": round(random.uniform(5, 200), 2),
        "category": random.choice(_CATEGORIES),
        "stock": random.randint(10, 100),
    }
    product.update(overrides)
    return product


def build_order(user_id: int, items: list[tuple[int, int]]) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "items": [{"product_id": pid, "quantity": qty} for pid, qty in items],
    }


def load_test_data(name: str) -> Any:
    """Load a JSON file from the ``data/`` folder (used for data-driven tests)."""
    path = ROOT_DIR / "data" / (name if name.endswith(".json") else f"{name}.json")
    return json.loads(path.read_text(encoding="utf-8"))
