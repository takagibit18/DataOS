from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.normalization.conflicts import ConflictResolver, SourceCandidate
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def normalizer() -> Normalizer:
    return Normalizer(RuleCatalog.from_yaml(ROOT / "configs" / "normalization.yml"))


@pytest.mark.parametrize("alias", ["星海数科", "星海数据科技有限公司", "Stellar Data"])
def test_supplier_aliases_share_canonical_id(normalizer: Normalizer, alias: str) -> None:
    result = normalizer.normalize_entity(alias, "supplier")

    assert result.canonical_id == "supplier-stellar"
    assert result.value == "星海数据科技有限公司"
    assert result.raw_value == alias


@pytest.mark.parametrize("alias", ["星图平台", "Atlas Governance", "星图数据治理平台"])
def test_product_aliases_share_canonical_id(normalizer: Normalizer, alias: str) -> None:
    assert normalizer.normalize_entity(alias, "product").canonical_id == "product-atlas"


@pytest.mark.parametrize("name", ["技术得分", "技术评分", "技术能力分"])
def test_metric_names_are_normalized(normalizer: Normalizer, name: str) -> None:
    result = normalizer.normalize_metric(name)

    assert result.value == "technical_score"
    assert result.confidence == 1


@pytest.mark.parametrize(
    ("raw", "expected"), [("优秀", "EXCELLENT"), ("优", "EXCELLENT"), ("A", "EXCELLENT")]
)
def test_enums_are_normalized(normalizer: Normalizer, raw: str, expected: str) -> None:
    assert normalizer.normalize_enum(raw, "quality").value == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.25亿元", Decimal("125000000")),
        ("3,200万元", Decimal("32000000")),
        ("¥850000", Decimal("850000")),
        ("950000 CNY", Decimal("950000")),
    ],
)
def test_money_units_are_normalized(
    normalizer: Normalizer,
    raw: str,
    expected: Decimal,
) -> None:
    result = normalizer.normalize_money(raw)

    assert result.value == expected
    assert result.unit == "CNY"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("87.5%", Decimal("0.875")), ("0.875", Decimal("0.875")), (87.5, Decimal("0.875"))],
)
def test_percentages_are_normalized(
    normalizer: Normalizer,
    raw: str | float,
    expected: Decimal,
) -> None:
    assert normalizer.normalize_percentage(raw).value == expected


@pytest.mark.parametrize("raw", ["2026年5月20日", "2026/05/20", "2026-05-20"])
def test_dates_are_normalized(normalizer: Normalizer, raw: str) -> None:
    assert normalizer.normalize_date(raw).value == date(2026, 5, 20)


def test_unknown_entity_is_preserved_and_flagged(normalizer: Normalizer) -> None:
    result = normalizer.normalize_entity("未知供应商", "supplier")

    assert result.value == "未知供应商"
    assert result.canonical_id is None
    assert result.matched is False


def test_conflict_resolution_preserves_candidates_and_uses_source_priority() -> None:
    resolver = ConflictResolver()
    candidates = [
        SourceCandidate(
            raw_value="1.2亿元",
            standard_value="120000000",
            source_id="document-v2",
            updated_at=datetime(2026, 6, 1, tzinfo=UTC),
            priority=70,
        ),
        SourceCandidate(
            raw_value="12500万元",
            standard_value="125000000",
            source_id="erp",
            updated_at=datetime(2026, 5, 20, tzinfo=UTC),
            priority=100,
        ),
    ]

    decision = resolver.resolve(candidates)

    assert decision.conflicted is True
    assert decision.adopted_value == "125000000"
    assert decision.adopted_source_id == "erp"
    assert decision.adopted_reason == "higher_source_priority"
    assert decision.candidates == candidates


def test_conflict_resolution_prefers_newer_value_at_equal_priority() -> None:
    resolver = ConflictResolver()
    candidates = [
        SourceCandidate(
            raw_value="v1",
            standard_value="legacy",
            source_id="source-v1",
            updated_at=datetime(2026, 1, 1, tzinfo=UTC),
            priority=80,
        ),
        SourceCandidate(
            raw_value="v2",
            standard_value="current",
            source_id="source-v2",
            updated_at=datetime(2026, 2, 1, tzinfo=UTC),
            priority=80,
        ),
    ]

    decision = resolver.resolve(candidates)

    assert decision.adopted_value == "current"
    assert decision.adopted_reason == "newer_source_update"


def test_conflict_resolver_rejects_empty_candidates() -> None:
    with pytest.raises(ValueError, match="at least one"):
        ConflictResolver().resolve([])
