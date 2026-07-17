from __future__ import annotations

import re
import unicodedata
from datetime import date

from app.domain.contracts import (
    Aggregation,
    OrderBy,
    QueryFilter,
    SemanticQueryPlan,
    SortDirection,
    TimeRange,
)
from app.normalization.rules import normalize_key
from app.normalization.service import Normalizer
from app.semantic_layer.catalog import MetricSpec, SemanticCatalog
from app.structured_query.validator import QueryPlanValidator


class SemanticParseError(ValueError):
    """Raised when a safe semantic query plan cannot be inferred."""


_CHINESE_NUMBERS = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


class LocalSemanticParser:
    """Deterministic Chinese/English parser constrained by the semantic catalog."""

    def __init__(
        self,
        catalog: SemanticCatalog,
        normalizer: Normalizer,
        *,
        max_limit: int = 500,
    ) -> None:
        self.catalog = catalog
        self.normalizer = normalizer
        self.validator = QueryPlanValidator(catalog, max_limit=max_limit)

    def parse(self, question: str) -> SemanticQueryPlan:
        text = unicodedata.normalize("NFKC", question).strip()
        if not text:
            raise SemanticParseError("问题不能为空，请明确要查询的指标。")
        folded = text.casefold()
        metric = self._find_metric(folded)
        if metric is None:
            raise SemanticParseError("未识别到可查询的指标，请说明评分、金额或数量口径。")

        entity_filter = self._find_supplier_filter(text)
        dimensions = self._find_dimensions(text, metric)
        aggregation = self._find_aggregation(text, metric)
        time_range = self._find_time_range(text)
        order_by, limit = self._find_ordering(text, metric, dimensions)

        rationale = [f"已识别指标：{metric.display_name}"]
        if dimensions:
            rationale.append("已按问题中的业务维度分组")
        if entity_filter is not None:
            rationale.append("已将供应商名称归一化为主数据标识")
        if time_range is not None:
            rationale.append("已应用问题中的时间范围")

        plan = SemanticQueryPlan(
            metric=metric.name,
            aggregation=aggregation,
            dimensions=dimensions,
            filters=[entity_filter] if entity_filter is not None else [],
            time_range=time_range,
            order_by=order_by,
            limit=limit,
            rationale=rationale,
        )
        return self.validator.validate(plan)

    def _find_metric(self, folded: str) -> MetricSpec | None:
        candidates: list[tuple[int, MetricSpec]] = []
        for metric in self.catalog.metrics.values():
            for synonym in metric.synonyms:
                if synonym.casefold() in folded:
                    candidates.append((len(synonym), metric))
        return max(candidates, key=lambda candidate: candidate[0])[1] if candidates else None

    def _find_supplier_filter(self, text: str) -> QueryFilter | None:
        normalized_question = normalize_key(text)
        matches: list[tuple[int, str, str]] = []
        for rule in self.normalizer.catalog.entity_rules.get("supplier", {}).values():
            for alias in rule.aliases:
                key = normalize_key(alias)
                if key and key in normalized_question:
                    matches.append((len(key), alias, rule.canonical_id))
        if not matches:
            return None
        _length, alias, canonical_id = max(matches, key=lambda item: item[0])
        normalized = self.normalizer.normalize_entity(alias, "supplier")
        return QueryFilter(
            field="supplier_id",
            value=normalized.canonical_id or canonical_id,
        )

    @staticmethod
    def _find_dimensions(text: str, metric: MetricSpec) -> list[str]:
        dimensions: list[str] = []
        if "product_category" in metric.dimensions and any(
            marker in text for marker in ("产品类别", "产品品类", "品类")
        ):
            dimensions.append("product_category")
        if "department" in metric.dimensions and "部门" in text:
            dimensions.append("department")
        supplier_markers = (
            "各供应商",
            "每家供应商",
            "哪家供应商",
            "供应商是谁",
            "供应商排名",
        )
        numbered_suppliers = re.search(r"(?:前)?[一二两三四五六七八九十\d]+家供应商", text)
        ranked_supplier = re.search(
            r"(?:最高|最低|最多|最少|最大|最小)(?:的)?供应商",
            text,
        )
        if (
            "supplier" in metric.dimensions
            and (
                any(marker in text for marker in supplier_markers)
                or numbered_suppliers
                or ranked_supplier
            )
            and "product_category" not in dimensions
        ):
            dimensions.append("supplier")
        return dimensions

    @staticmethod
    def _find_aggregation(text: str, metric: MetricSpec) -> Aggregation:
        if any(marker in text for marker in ("平均", "均值")):
            candidate = Aggregation.AVG
            if candidate in metric.allowed_aggregations:
                return candidate
        if any(marker in text for marker in ("数量", "多少家")):
            candidate = Aggregation.COUNT
            if candidate in metric.allowed_aggregations:
                return candidate
        return metric.default_aggregation

    @staticmethod
    def _find_time_range(text: str) -> TimeRange | None:
        match = re.search(r"(?P<year>20\d{2})年", text)
        if match is None:
            return None
        year = int(match.group("year"))
        if "上半年" in text:
            return TimeRange(start=date(year, 1, 1), end=date(year, 6, 30))
        if "下半年" in text:
            return TimeRange(start=date(year, 7, 1), end=date(year, 12, 31))
        return TimeRange(start=date(year, 1, 1), end=date(year, 12, 31))

    @staticmethod
    def _find_ordering(
        text: str,
        metric: MetricSpec,
        dimensions: list[str],
    ) -> tuple[OrderBy | None, int]:
        direction: SortDirection | None = None
        if any(marker in text.casefold() for marker in ("最高", "最多", "最大", "top")):
            direction = SortDirection.DESC
        elif any(marker in text for marker in ("最低", "最少", "最小")):
            direction = SortDirection.ASC

        limit = 100
        top_match = re.search(r"(?:前)?([一二两三四五六七八九十]|\d+)家供应商", text)
        if top_match is not None:
            raw_limit = top_match.group(1)
            limit = int(raw_limit) if raw_limit.isdigit() else _CHINESE_NUMBERS[raw_limit]
        elif direction is not None and dimensions:
            limit = 1
        order_by = OrderBy(field=metric.name, direction=direction) if direction else None
        return order_by, limit
