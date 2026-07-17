from __future__ import annotations

from collections import defaultdict
from typing import Literal

from fastapi import APIRouter
from sqlalchemy import select

from app.api.dependencies import SessionDep
from app.domain.models import Department, EntityAlias, MetricDefinition, ProductService, Supplier

router = APIRouter(tags=["governance"])


@router.get("/entities")
def list_entities(
    session: SessionDep,
    entity_type: Literal["supplier", "product", "department"] = "supplier",
) -> dict[str, list[dict[str, object]]]:
    aliases: defaultdict[str, list[str]] = defaultdict(list)
    if entity_type != "department":
        for alias in session.scalars(
            select(EntityAlias)
            .where(EntityAlias.entity_type == entity_type)
            .order_by(EntityAlias.priority.desc())
        ):
            aliases[alias.canonical_entity_id].append(alias.alias)
    items: list[dict[str, object]]
    if entity_type == "supplier":
        items = [
            {
                "id": entity.id,
                "entity_type": entity_type,
                "canonical_name": entity.canonical_name,
                "name_en": entity.name_en,
                "status": entity.status,
                "aliases": aliases[entity.id],
            }
            for entity in session.scalars(select(Supplier).order_by(Supplier.canonical_name))
        ]
    elif entity_type == "product":
        items = [
            {
                "id": entity.id,
                "entity_type": entity_type,
                "canonical_name": entity.canonical_name,
                "name_en": entity.name_en,
                "category": entity.category,
                "status": entity.status,
                "aliases": aliases[entity.id],
            }
            for entity in session.scalars(
                select(ProductService).order_by(ProductService.canonical_name)
            )
        ]
    else:
        items = [
            {
                "id": entity.id,
                "entity_type": entity_type,
                "canonical_name": entity.name,
                "code": entity.code,
                "aliases": [],
            }
            for entity in session.scalars(select(Department).order_by(Department.name))
        ]
    return {"items": items}


@router.get("/metrics")
def list_metrics(session: SessionDep) -> dict[str, list[dict[str, object]]]:
    metrics = session.scalars(select(MetricDefinition).order_by(MetricDefinition.id)).all()
    return {
        "items": [
            {
                "id": metric.id,
                "display_name": metric.display_name,
                "business_definition": metric.business_definition,
                "formula": metric.formula,
                "allowed_aggregations": metric.allowed_aggregations,
                "supported_dimensions": metric.supported_dimensions,
                "time_field": metric.time_field,
                "data_source": metric.data_source,
                "caliber_note": metric.caliber_note,
            }
            for metric in metrics
        ]
    }
