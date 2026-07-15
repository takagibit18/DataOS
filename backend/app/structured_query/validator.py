from __future__ import annotations

from app.domain.contracts import SemanticQueryPlan
from app.semantic_layer.catalog import SemanticCatalog


class QueryPlanValidationError(ValueError):
    """Raised when a query plan is outside the semantic catalog."""


class QueryPlanValidator:
    def __init__(self, catalog: SemanticCatalog, max_limit: int = 500) -> None:
        self.catalog = catalog
        self.max_limit = max_limit

    def validate(self, plan: SemanticQueryPlan) -> SemanticQueryPlan:
        metric = self.catalog.metrics.get(plan.metric)
        if metric is None:
            raise QueryPlanValidationError(f"unknown metric: {plan.metric}")
        if plan.aggregation not in metric.allowed_aggregations:
            raise QueryPlanValidationError(
                f"aggregation {plan.aggregation} is not allowed for metric {plan.metric}"
            )
        for dimension in plan.dimensions:
            if dimension not in metric.dimensions:
                raise QueryPlanValidationError(
                    f"dimension {dimension!r} is not supported by metric {plan.metric!r}"
                )
        source = self.catalog.source_for(metric)
        for query_filter in plan.filters:
            if query_filter.field not in source.filters:
                raise QueryPlanValidationError(
                    f"filter {query_filter.field!r} is not supported by metric {plan.metric!r}"
                )
            if query_filter.operator not in {"eq", "ne", "in", "gte", "lte"}:
                raise QueryPlanValidationError(
                    f"filter operator {query_filter.operator!r} is not supported"
                )
            if query_filter.operator == "in" and not isinstance(query_filter.value, list):
                raise QueryPlanValidationError("the 'in' filter requires a list value")
        if plan.time_range is not None and source.time_expression is None:
            raise QueryPlanValidationError(f"metric {plan.metric!r} has no time dimension")
        if plan.order_by is not None and plan.order_by.field not in {
            plan.metric,
            *plan.dimensions,
        }:
            raise QueryPlanValidationError(
                f"order field {plan.order_by.field!r} is not selected by the plan"
            )
        if plan.limit > self.max_limit:
            raise QueryPlanValidationError(
                f"limit {plan.limit} exceeds the configured maximum {self.max_limit}"
            )
        return plan
