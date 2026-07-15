from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.domain.contracts import Aggregation, SemanticQueryPlan
from app.security.sql import audit_select
from app.semantic_layer.catalog import SemanticCatalog
from app.structured_query.validator import QueryPlanValidator


@dataclass(frozen=True)
class CompiledQuery:
    sql: str
    params: dict[str, Any]
    columns: tuple[str, ...]
    plan: SemanticQueryPlan


class SafeSQLCompiler:
    """Compile validated plans using only catalog-owned SQL fragments and binds."""

    def __init__(self, catalog: SemanticCatalog, *, max_limit: int = 500) -> None:
        self.catalog = catalog
        self.validator = QueryPlanValidator(catalog, max_limit=max_limit)

    def compile(self, plan: SemanticQueryPlan) -> CompiledQuery:
        self.validator.validate(plan)
        metric = self.catalog.metric(plan.metric)
        source = self.catalog.source_for(metric)

        select_parts: list[str] = []
        columns: list[str] = []
        joins = list(source.joins)
        group_by: list[str] = []
        for dimension_name in plan.dimensions:
            dimension = self.catalog.dimension_for(dimension_name, metric.source)
            joins.extend(dimension.joins)
            for alias, expression in dimension.columns:
                select_parts.append(f"{expression} AS {alias}")
                columns.append(alias)
            group_by.extend(dimension.group_by)

        aggregate = self._aggregate_expression(
            plan.aggregation,
            metric.expression,
            distinct=metric.distinct,
        )
        select_parts.append(f"{aggregate} AS {metric.name}")
        columns.append(metric.name)

        params: dict[str, Any] = {}
        where_parts: list[str] = []
        for index, query_filter in enumerate(plan.filters):
            expression = source.filters[query_filter.field]
            base_name = query_filter.field if index == 0 else f"{query_filter.field}_{index + 1}"
            if query_filter.operator == "in":
                assert isinstance(query_filter.value, list)
                placeholders: list[str] = []
                for value_index, value in enumerate(query_filter.value):
                    parameter = f"{base_name}_{value_index + 1}"
                    placeholders.append(f":{parameter}")
                    params[parameter] = value
                where_parts.append(f"{expression} IN ({', '.join(placeholders)})")
            else:
                operator = {"eq": "=", "ne": "!=", "gte": ">=", "lte": "<="}[
                    query_filter.operator
                ]
                where_parts.append(f"{expression} {operator} :{base_name}")
                params[base_name] = query_filter.value

        if plan.time_range is not None:
            assert source.time_expression is not None
            where_parts.extend(
                (
                    f"{source.time_expression} >= :start_date",
                    f"{source.time_expression} <= :end_date",
                )
            )
            params["start_date"] = plan.time_range.start.isoformat()
            params["end_date"] = plan.time_range.end.isoformat()

        sql_parts = [
            f"SELECT {', '.join(select_parts)}",
            f"FROM {source.from_clause}",
            *self._deduplicate(joins),
        ]
        if where_parts:
            sql_parts.append(f"WHERE {' AND '.join(where_parts)}")
        if group_by:
            sql_parts.append(f"GROUP BY {', '.join(self._deduplicate(group_by))}")
        if plan.order_by is not None:
            sql_parts.append(f"ORDER BY {plan.order_by.field} {plan.order_by.direction.value}")
        sql_parts.append("LIMIT :limit")
        params["limit"] = plan.limit
        sql = " ".join(sql_parts)
        audit_select(sql)
        return CompiledQuery(sql=sql, params=params, columns=tuple(columns), plan=plan)

    @staticmethod
    def _aggregate_expression(
        aggregation: Aggregation,
        expression: str,
        *,
        distinct: bool,
    ) -> str:
        value = f"DISTINCT {expression}" if distinct else expression
        return f"{aggregation.value}({value})"

    @staticmethod
    def _deduplicate(values: list[str]) -> list[str]:
        return list(dict.fromkeys(values))
