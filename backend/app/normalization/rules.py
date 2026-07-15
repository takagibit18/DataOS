from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml


def normalize_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", normalized)


@dataclass(frozen=True)
class EntityRule:
    canonical_id: str
    canonical_name: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class MoneyRules:
    currency: str
    markers: tuple[str, ...]
    multipliers: dict[str, Decimal]


class RuleCatalog:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.version = str(raw["version"])
        self.entity_rules: dict[str, dict[str, EntityRule]] = {}
        self.entity_lookup: dict[str, dict[str, EntityRule]] = {}
        for entity_type, entities in raw["entities"].items():
            typed_rules: dict[str, EntityRule] = {}
            typed_lookup: dict[str, EntityRule] = {}
            for canonical_id, config in entities.items():
                rule = EntityRule(
                    canonical_id=canonical_id,
                    canonical_name=str(config["canonical_name"]),
                    aliases=tuple(str(alias) for alias in config["aliases"]),
                )
                typed_rules[canonical_id] = rule
                for alias in rule.aliases:
                    typed_lookup[normalize_key(alias)] = rule
            self.entity_rules[entity_type] = typed_rules
            self.entity_lookup[entity_type] = typed_lookup

        self.metric_lookup = {
            normalize_key(alias): metric
            for metric, aliases in raw["metrics"].items()
            for alias in aliases
        }
        self.enum_lookup = {
            enum_type: {
                normalize_key(alias): standard
                for standard, aliases in groups.items()
                for alias in aliases
            }
            for enum_type, groups in raw["enums"].items()
        }
        money = raw["units"]["money"]
        self.money = MoneyRules(
            currency=str(money["currency"]),
            markers=tuple(str(marker) for marker in money["markers"]),
            multipliers={unit: Decimal(str(value)) for unit, value in money["multipliers"].items()},
        )
        self.percentage_divide_if_greater_than_one = bool(
            raw["units"]["percentage"]["divide_if_greater_than_one"]
        )
        self.date_formats = tuple(str(value) for value in raw["date_formats"])

    @classmethod
    def from_yaml(cls, path: Path) -> RuleCatalog:
        with path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        if not isinstance(raw, dict):
            raise ValueError("normalization rules must be a mapping")
        return cls(raw)
