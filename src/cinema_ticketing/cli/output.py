"""Representasi JSON untuk hasil service di terminal."""

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any


def _serialize(value: Any) -> dict[str, Any] | str:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def print_json(result: object) -> None:
    print(json.dumps(result, default=_serialize, ensure_ascii=False, indent=2))
