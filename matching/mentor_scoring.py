from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

FREQUENCY_RANK: Final[Mapping[str, int]] = MappingProxyType(
    {
        "negyedévente": 1,
        "havonta": 2,
        "kéthetente": 3,
        "hetente": 4,
    }
)

LANGUAGE_LEVEL_RANK: Final[Mapping[str, int]] = MappingProxyType(
    {
        "A1": 1,
        "A2": 2,
        "B1": 3,
        "B2": 4,
        "C1": 5,
        "C2": 6,
    }
)


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().casefold().split())
