from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.normalization.rules import RuleCatalog, normalize_key


@dataclass(frozen=True)
class NormalizationResult:
    raw_value: Any
    value: Any
    matched: bool
    confidence: float
    rule_id: str | None = None
    canonical_id: str | None = None
    unit: str | None = None


class NormalizationError(ValueError):
    pass


class Normalizer:
    def __init__(self, catalog: RuleCatalog) -> None:
        self.catalog = catalog

    def normalize_entity(self, raw_value: str, entity_type: str) -> NormalizationResult:
        lookup = self.catalog.entity_lookup.get(entity_type)
        if lookup is None:
            raise NormalizationError(f"unknown entity type: {entity_type}")
        rule = lookup.get(normalize_key(raw_value))
        if rule is None:
            return NormalizationResult(
                raw_value=raw_value,
                value=raw_value.strip(),
                matched=False,
                confidence=0,
            )
        return NormalizationResult(
            raw_value=raw_value,
            value=rule.canonical_name,
            matched=True,
            confidence=1,
            rule_id=f"entity:{entity_type}:{rule.canonical_id}",
            canonical_id=rule.canonical_id,
        )

    def normalize_metric(self, raw_value: str) -> NormalizationResult:
        metric = self.catalog.metric_lookup.get(normalize_key(raw_value))
        return NormalizationResult(
            raw_value=raw_value,
            value=metric or raw_value.strip(),
            matched=metric is not None,
            confidence=1 if metric else 0,
            rule_id=f"metric:{metric}" if metric else None,
        )

    def normalize_enum(self, raw_value: str, enum_type: str) -> NormalizationResult:
        lookup = self.catalog.enum_lookup.get(enum_type)
        if lookup is None:
            raise NormalizationError(f"unknown enum type: {enum_type}")
        value = lookup.get(normalize_key(raw_value))
        return NormalizationResult(
            raw_value=raw_value,
            value=value or raw_value.strip(),
            matched=value is not None,
            confidence=1 if value else 0,
            rule_id=f"enum:{enum_type}:{value}" if value else None,
        )

    def normalize_money(self, raw_value: str | int | float | Decimal) -> NormalizationResult:
        text = unicodedata.normalize("NFKC", str(raw_value)).strip().replace(",", "")
        for marker in self.catalog.money.markers:
            text = re.sub(re.escape(unicodedata.normalize("NFKC", marker)), "", text, flags=re.I)
        multiplier = Decimal(1)
        matched_unit = "元"
        for unit in sorted(self.catalog.money.multipliers, key=len, reverse=True):
            if unit in text:
                multiplier = self.catalog.money.multipliers[unit]
                matched_unit = unit
                text = text.replace(unit, "")
                break
        number_match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
        if number_match is None:
            raise NormalizationError(f"invalid money value: {raw_value}")
        try:
            value = Decimal(number_match.group(0)) * multiplier
        except InvalidOperation as error:
            raise NormalizationError(f"invalid money value: {raw_value}") from error
        return NormalizationResult(
            raw_value=raw_value,
            value=value,
            matched=True,
            confidence=1,
            rule_id=f"money:{matched_unit}",
            unit=self.catalog.money.currency,
        )

    def normalize_percentage(self, raw_value: str | int | float | Decimal) -> NormalizationResult:
        text = unicodedata.normalize("NFKC", str(raw_value)).strip()
        has_percent = text.endswith("%")
        if has_percent:
            text = text[:-1]
        try:
            value = Decimal(text)
        except InvalidOperation as error:
            raise NormalizationError(f"invalid percentage value: {raw_value}") from error
        if has_percent or (
            self.catalog.percentage_divide_if_greater_than_one and value > Decimal(1)
        ):
            value /= Decimal(100)
        return NormalizationResult(
            raw_value=raw_value,
            value=value,
            matched=True,
            confidence=1,
            rule_id="percentage:decimal",
            unit="ratio",
        )

    def normalize_date(self, raw_value: str | date | datetime) -> NormalizationResult:
        if isinstance(raw_value, datetime):
            value = raw_value.date()
        elif isinstance(raw_value, date):
            value = raw_value
        else:
            value = None
            for date_format in self.catalog.date_formats:
                try:
                    value = datetime.strptime(raw_value.strip(), date_format).date()
                    break
                except ValueError:
                    continue
            if value is None:
                raise NormalizationError(f"invalid date value: {raw_value}")
        return NormalizationResult(
            raw_value=raw_value,
            value=value,
            matched=True,
            confidence=1,
            rule_id="date:iso8601",
            unit="date",
        )
