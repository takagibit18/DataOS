from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.domain.models import (
    Base,
    Contract,
    Department,
    EntityAlias,
    Evaluation,
    MetricDefinition,
    Payment,
    ProcurementProject,
    ProductService,
    Supplier,
)
from app.storage.repositories import SupplierRepository
from app.storage.seed import seed_business_data


@pytest.fixture
def session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def test_seed_builds_complete_supplier_graph(session: Session) -> None:
    summary = seed_business_data(session)

    assert summary.suppliers == 10
    assert summary.product_categories == 4
    assert summary.departments == 4
    assert summary.contracts == 10
    assert summary.payments == 20
    assert summary.evaluations == 20
    assert session.scalar(select(func.count(ProcurementProject.id))) == 6
    assert session.scalar(select(func.count(MetricDefinition.id))) >= 6


def test_seeded_relationships_connect_supplier_products_projects_and_payments(
    session: Session,
) -> None:
    seed_business_data(session)

    supplier = session.get(Supplier, "supplier-stellar")
    assert supplier is not None
    assert supplier.products
    assert supplier.projects
    assert len(supplier.evaluations) == 2
    assert supplier.contracts
    assert supplier.contracts[0].payments


def test_aliases_and_metrics_are_queryable(session: Session) -> None:
    seed_business_data(session)

    alias = session.scalar(select(EntityAlias).where(EntityAlias.alias == "Stellar Data"))
    metric = session.get(MetricDefinition, "technical_score")

    assert alias is not None
    assert alias.canonical_entity_id == "supplier-stellar"
    assert metric is not None
    assert metric.allowed_aggregations == ["AVG", "MIN", "MAX"]
    assert "supplier" in metric.supported_dimensions


def test_contract_and_payment_amounts_use_decimal_values(session: Session) -> None:
    seed_business_data(session)

    contract_total = session.scalar(select(func.sum(Contract.amount)))
    payment_total = session.scalar(select(func.sum(Payment.amount)))

    assert isinstance(contract_total, Decimal)
    assert contract_total == Decimal("151000000.00")
    assert payment_total == Decimal("120800000.00")


def test_seed_is_idempotent(session: Session) -> None:
    first = seed_business_data(session)
    second = seed_business_data(session)

    assert second == first
    assert session.scalar(select(func.count(Supplier.id))) == 10
    assert session.scalar(select(func.count(ProductService.id))) == 8
    assert session.scalar(select(func.count(Evaluation.id))) == 20
    assert session.scalar(select(func.count(Department.id))) == 4


def test_supplier_repository_resolves_alias(session: Session) -> None:
    seed_business_data(session)

    resolved = SupplierRepository(session).resolve("Stellar Data")

    assert resolved is not None
    assert resolved.id == "supplier-stellar"
