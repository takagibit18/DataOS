from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.domain.contracts import Aggregation


class SemanticCatalogError(ValueError):
    """Raised when the semantic-layer configuration is invalid."""


@dataclass(frozen=True)
class SourceSpec:
    name: str
    from_clause: str
    joins: tuple[str, ...]
    time_expression: str | None
    filters: dict[str, str]


@dataclass(frozen=True)
class MetricSpec:
    name: str
    display_name: str
    source: str
    expression: str
    default_aggregation: Aggregation
    allowed_aggregations: tuple[Aggregation, ...]
    dimensions: tuple[str, ...]
    synonyms: tuple[str, ...]
    distinct: bool


@dataclass(frozen=True)
class DimensionSourceSpec:
    joins: tuple[str, ...]
    columns: tuple[tuple[str, str], ...]
    group_by: tuple[str, ...]


@dataclass(frozen=True)
class DimensionSpec:
    name: str
    display_name: str
    synonyms: tuple[str, ...]
    sources: dict[str, DimensionSourceSpec]


class SemanticCatalog:
    """Validated, immutable view of the YAML semantic layer."""

    def __init__(self, raw: dict[str, Any]) -> None:
        self.version = str(raw.get("version", ""))
        if not self.version:
            raise SemanticCatalogError("semantic catalog version is required")

        self.sources = {
            name: SourceSpec(
                name=name,
                from_clause=str(config["from_clause"]),
                joins=tuple(str(value) for value in config.get("joins", [])),
                time_expression=(
                    str(config["time_expression"])
                    if config.get("time_expression") is not None
                    else None
                ),
                filters={str(key): str(value) for key, value in config.get("filters", {}).items()},
            )
            for name, config in self._mapping(raw, "sources").items()
        }
        self.metrics = {
            name: MetricSpec(
                name=name,
                display_name=str(config["display_name"]),
                source=str(config["source"]),
                expression=str(config["expression"]),
                default_aggregation=Aggregation(str(config["default_aggregation"])),
                allowed_aggregations=tuple(
                    Aggregation(str(value)) for value in config["allowed_aggregations"]
                ),
                dimensions=tuple(str(value) for value in config["dimensions"]),
                synonyms=tuple(str(value) for value in config["synonyms"]),
                distinct=bool(config.get("distinct", False)),
            )
            for name, config in self._mapping(raw, "metrics").items()
        }
        self.dimensions = {
            name: DimensionSpec(
                name=name,
                display_name=str(config["display_name"]),
                synonyms=tuple(str(value) for value in config["synonyms"]),
                sources={
                    source_name: DimensionSourceSpec(
                        joins=tuple(str(value) for value in source_config.get("joins", [])),
                        columns=tuple(
                            (str(alias), str(expression))
                            for alias, expression in source_config["columns"].items()
                        ),
                        group_by=tuple(str(value) for value in source_config["group_by"]),
                    )
                    for source_name, source_config in config["sources"].items()
                },
            )
            for name, config in self._mapping(raw, "dimensions").items()
        }
        self._validate_references()

    @staticmethod
    def _mapping(raw: dict[str, Any], field: str) -> dict[str, Any]:
        value = raw.get(field)
        if not isinstance(value, dict):
            raise SemanticCatalogError(f"semantic catalog {field} must be a mapping")
        return value

    def _validate_references(self) -> None:
        for metric in self.metrics.values():
            if metric.source not in self.sources:
                raise SemanticCatalogError(
                    f"metric {metric.name!r} references unknown source {metric.source!r}"
                )
            for dimension in metric.dimensions:
                spec = self.dimensions.get(dimension)
                if spec is None or metric.source not in spec.sources:
                    raise SemanticCatalogError(
                        f"metric {metric.name!r} has unsupported dimension {dimension!r}"
                    )

    @classmethod
    def from_yaml(cls, path: Path) -> SemanticCatalog:
        with path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
        if not isinstance(raw, dict):
            raise SemanticCatalogError("semantic catalog must be a mapping")
        return cls(raw)

    def metric(self, name: str) -> MetricSpec:
        try:
            return self.metrics[name]
        except KeyError as error:
            raise SemanticCatalogError(f"unknown metric: {name}") from error

    def source_for(self, metric: MetricSpec) -> SourceSpec:
        return self.sources[metric.source]

    def dimension_for(self, name: str, source: str) -> DimensionSourceSpec:
        try:
            return self.dimensions[name].sources[source]
        except KeyError as error:
            raise SemanticCatalogError(
                f"dimension {name!r} is not available for source {source!r}"
            ) from error
