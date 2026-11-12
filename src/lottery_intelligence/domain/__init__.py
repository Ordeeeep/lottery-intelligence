"""Domain layer: lottery rules and value objects, free of I/O."""

from __future__ import annotations

from .draw import Draw, DrawKey
from .registry import get_spec, list_specs, load_catalog
from .spec import ExtraFieldKind, ExtraFieldSpec, LotterySpec, NumberOrder, NumberRules

__all__ = [
    "Draw",
    "DrawKey",
    "ExtraFieldKind",
    "ExtraFieldSpec",
    "LotterySpec",
    "NumberOrder",
    "NumberRules",
    "get_spec",
    "list_specs",
    "load_catalog",
]
