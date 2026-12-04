"""JSON Schema validation against files in the ``schemas/`` folder."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from framework.config import ROOT_DIR

SCHEMA_DIR = ROOT_DIR / "schemas"


@lru_cache(maxsize=None)
def load_schema(name: str) -> dict[str, Any]:
    file = SCHEMA_DIR / (name if name.endswith(".json") else f"{name}.json")
    return json.loads(Path(file).read_text(encoding="utf-8"))


# Lets one schema reuse another with {"$ref": "user.json"}.
_REGISTRY = Registry(retrieve=lambda uri: DRAFT202012.create_resource(load_schema(uri)))


def schema_errors(instance: Any, name: str) -> list[str]:
    """Return a readable list of every schema violation (empty list means valid)."""
    validator = Draft202012Validator(load_schema(name), registry=_REGISTRY, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in errors]


def validate_schema(instance: Any, name: str) -> None:
    errors = schema_errors(instance, name)
    if errors:
        raise AssertionError(f"Response does not match schema '{name}':\n  - " + "\n  - ".join(errors))
