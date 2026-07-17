from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.models import (
    Contract,
    DataSource,
    Department,
    EntityAlias,
    Evaluation,
    MetricDefinition,
    Payment,
    ProcurementProject,
    ProductService,
    Supplier,
)
from app.storage.repositories import normalize_lookup

ModelT = TypeVar("ModelT")


@dataclass(frozen=True)
class SeedSummary:
    suppliers: int
    product_categories: int
    departments: int
    contracts: int
    payments: int
    evaluations: int


SUPPLIERS: tuple[tuple[str, str, str, str], ...] = (
    ("supplier-stellar", "星海数据科技有限公司", "Stellar Data", "AA"),
    ("supplier-cloudridge", "云岚智算有限公司", "Cloudridge Compute", "AA"),
    ("supplier-horizon", "远衡软件股份有限公司", "Horizon Balance", "A"),
    ("supplier-meridian", "经纬联创科技有限公司", "Meridian Nexus", "A"),
    ("supplier-cypress", "柏舟信息技术有限公司", "Cypress Ark", "A"),
    ("supplier-bluevault", "蓝穹安全科技有限公司", "Bluevault Security", "AA"),
    ("supplier-wavefront", "凌波云服务有限公司", "Wavefront Services", "A"),
    ("supplier-dawnlight", "启明集成科技有限公司", "Dawnlight Integration", "A"),
    ("supplier-bedrock", "磐石数据库技术有限公司", "Bedrock Database", "AA"),
    ("supplier-evergreen", "常青咨询服务有限公司", "Evergreen Advisory", "A"),
)

PRODUCTS: tuple[tuple[str, str, str, str], ...] = (
    ("product-atlas", "星图数据治理平台", "Atlas Governance", "数据治理平台"),
    ("product-compass", "罗盘元数据中心", "Compass Metadata", "数据治理平台"),
    ("product-nimbus", "云霄弹性计算服务", "Nimbus Compute", "云计算服务"),
    ("product-tide", "潮汐托管云", "Tide Managed Cloud", "云计算服务"),
    ("product-keystone", "基石分布式数据库", "Keystone DB", "数据库"),
    ("product-stream", "流光实时数据库", "Streamlight DB", "数据库"),
    ("product-shield", "穹盾数据安全平台", "Skyshield Security", "安全服务"),
    ("product-audit", "明鉴安全审计服务", "Clearview Audit", "安全服务"),
)

DEPARTMENTS: tuple[tuple[str, str, str], ...] = (
    ("dept-data", "DATA", "数据管理部"),
    ("dept-tech", "TECH", "技术创新部"),
    ("dept-procurement", "PROC", "采购管理部"),
    ("dept-risk", "RISK", "风险合规部"),
)


def _upsert(session: Session, model: type[ModelT], entity_id: str, **values: Any) -> ModelT:
    entity = session.get(model, entity_id)
    if entity is None:
        entity = model(id=entity_id, **values)  # type: ignore[call-arg]
        session.add(entity)
    else:
        for key, value in values.items():
            setattr(entity, key, value)
    return entity


def _seed_reference_data(session: Session) -> None:
    _upsert(
        session,
        DataSource,
        "source-erp",
        name="合成 ERP 业务快照",
        source_type="STRUCTURED",
        version="2026.06",
        priority=100,
        uri="data/samples",
        checksum="synthetic-erp-202606",
    )
    for supplier_id, name, name_en, rating in SUPPLIERS:
        _upsert(
            session,
            Supplier,
            supplier_id,
            canonical_name=name,
            name_en=name_en,
            status="ACTIVE",
            country="中国",
            registered_date=date(2018, 1, 1),
            credit_rating=rating,
        )
    for product_id, name, name_en, category in PRODUCTS:
        _upsert(
            session,
            ProductService,
            product_id,
            canonical_name=name,
            name_en=name_en,
            category=category,
            description=f"面向企业采购演示的合成{category}产品。",
            status="ACTIVE",
        )
    for department_id, code, name in DEPARTMENTS:
        _upsert(session, Department, department_id, code=code, name=name)
    session.flush()


def _seed_aliases(session: Session) -> None:
    short_names = {
        "supplier-stellar": "星海数科",
        "supplier-cloudridge": "云岚智算",
        "supplier-horizon": "远衡软件",
        "supplier-meridian": "经纬联创",
        "supplier-cypress": "柏舟信息",
        "supplier-bluevault": "蓝穹安全",
        "supplier-wavefront": "凌波云服",
        "supplier-dawnlight": "启明集成",
        "supplier-bedrock": "磐石数据库",
        "supplier-evergreen": "常青咨询",
    }
    for supplier_id, canonical_name, name_en, _rating in SUPPLIERS:
        aliases = (canonical_name, short_names[supplier_id], name_en)
        for index, alias in enumerate(aliases):
            _upsert(
                session,
                EntityAlias,
                f"alias-{supplier_id}-{index}",
                entity_type="supplier",
                alias=alias,
                normalized_alias=normalize_lookup(alias),
                canonical_entity_id=supplier_id,
                source="synthetic-seed",
                priority=100 - index,
            )
    for product_id, canonical_name, name_en, _category in PRODUCTS:
        for index, alias in enumerate((canonical_name, name_en)):
            _upsert(
                session,
                EntityAlias,
                f"alias-{product_id}-{index}",
                entity_type="product",
                alias=alias,
                normalized_alias=normalize_lookup(alias),
                canonical_entity_id=product_id,
                source="synthetic-seed",
                priority=100 - index,
            )


def _seed_metrics(session: Session) -> None:
    metrics = (
        (
            "contract_amount",
            "合同金额",
            "合同含税金额总计",
            "SUM(contracts.amount)",
            "amount",
            ["SUM", "MIN", "MAX"],
            ["supplier", "department"],
            "signed_date",
            "contracts",
            "按生效合同人民币金额统计。",
        ),
        (
            "payment_amount",
            "已付款金额",
            "已支付且状态为 PAID 的金额",
            "SUM(payments.amount)",
            "amount",
            ["SUM", "MIN", "MAX"],
            ["supplier", "department"],
            "payment_date",
            "payments",
            "仅统计已支付记录。",
        ),
        (
            "supplier_count",
            "供应商数量",
            "去重供应商数量",
            "COUNT(DISTINCT suppliers.id)",
            "supplier_id",
            ["COUNT"],
            ["product_category", "department"],
            None,
            "suppliers",
            "按 canonical supplier 去重。",
        ),
        (
            "overall_score",
            "综合评分",
            "评测综合评分平均值",
            "AVG(evaluations.overall_score)",
            "overall_score",
            ["AVG", "MIN", "MAX"],
            ["supplier", "product_category", "department"],
            "evaluation_date",
            "evaluations",
            "同一供应商在筛选期内的评测记录等权平均。",
        ),
        (
            "technical_score",
            "技术评分",
            "评测技术维度平均分",
            "AVG(evaluations.technical_score)",
            "technical_score",
            ["AVG", "MIN", "MAX"],
            ["supplier", "product_category", "department"],
            "evaluation_date",
            "evaluations",
            "满分 100，按评测记录等权平均。",
        ),
        (
            "delivery_score",
            "交付评分",
            "评测交付维度平均分",
            "AVG(evaluations.delivery_score)",
            "delivery_score",
            ["AVG", "MIN", "MAX"],
            ["supplier", "product_category", "department"],
            "evaluation_date",
            "evaluations",
            "满分 100，按评测记录等权平均。",
        ),
    )
    for row in metrics:
        (
            metric_id,
            display,
            definition,
            formula,
            field,
            aggregations,
            dimensions,
            time_field,
            source,
            note,
        ) = row
        _upsert(
            session,
            MetricDefinition,
            metric_id,
            display_name=display,
            business_definition=definition,
            formula=formula,
            field_name=field,
            allowed_aggregations=aggregations,
            supported_dimensions=dimensions,
            time_field=time_field,
            data_source=source,
            caliber_note=note,
        )


def _seed_relationships(session: Session) -> None:
    product_ids = [row[0] for row in PRODUCTS]
    supplier_ids = [row[0] for row in SUPPLIERS]
    for index, supplier_id in enumerate(supplier_ids):
        supplier = session.get(Supplier, supplier_id)
        assert supplier is not None
        selected = [
            session.get(ProductService, product_ids[index % len(product_ids)]),
            session.get(ProductService, product_ids[(index + 3) % len(product_ids)]),
        ]
        known = {product.id for product in supplier.products}
        supplier.products.extend(
            product for product in selected if product and product.id not in known
        )

    project_specs = (
        ("project-governance", "PRJ-2026-001", "数据治理能力升级采购", "dept-data", "50000000"),
        ("project-cloud", "PRJ-2026-002", "弹性计算资源采购", "dept-tech", "65000000"),
        ("project-database", "PRJ-2026-003", "核心数据库替换采购", "dept-tech", "42000000"),
        ("project-security", "PRJ-2026-004", "数据安全治理采购", "dept-risk", "35000000"),
        ("project-integration", "PRJ-2026-005", "采购系统集成服务", "dept-procurement", "30000000"),
        ("project-advisory", "PRJ-2026-006", "供应商治理咨询", "dept-procurement", "18000000"),
    )
    for index, (project_id, code, name, department_id, budget) in enumerate(project_specs):
        project = _upsert(
            session,
            ProcurementProject,
            project_id,
            project_code=code,
            name=name,
            department_id=department_id,
            budget_amount=Decimal(budget),
            start_date=date(2025, 10, 1),
            end_date=date(2026, 12, 31),
            status="ACTIVE",
        )
        session.flush()
        expected_ids = {
            supplier_ids[(index * 2) % len(supplier_ids)],
            supplier_ids[(index * 2 + 1) % len(supplier_ids)],
            supplier_ids[(index * 2 + 2) % len(supplier_ids)],
        }
        existing = {supplier.id for supplier in project.suppliers}
        project.suppliers.extend(
            supplier
            for supplier_id in expected_ids - existing
            if (supplier := session.get(Supplier, supplier_id)) is not None
        )


def _seed_contracts_and_payments(session: Session) -> None:
    supplier_ids = [row[0] for row in SUPPLIERS]
    project_ids = (
        "project-governance",
        "project-cloud",
        "project-database",
        "project-security",
        "project-integration",
        "project-advisory",
    )
    department_ids = (
        "dept-data",
        "dept-tech",
        "dept-tech",
        "dept-risk",
        "dept-procurement",
        "dept-procurement",
    )
    amounts = (18, 32, 15, 12, 9, 11, 20, 14, 13, 7)
    for index, (supplier_id, amount_million) in enumerate(zip(supplier_ids, amounts, strict=True)):
        contract_id = f"contract-{index + 1:02d}"
        amount = Decimal(amount_million) * Decimal("1000000")
        contract = _upsert(
            session,
            Contract,
            contract_id,
            contract_number=f"SYN-2026-{index + 1:03d}",
            project_id=project_ids[index % len(project_ids)],
            supplier_id=supplier_id,
            department_id=department_ids[index % len(department_ids)],
            data_source_id="source-erp",
            signed_date=date(2026, (index % 6) + 1, 10),
            amount=amount,
            currency="CNY",
            status="ACTIVE",
            version="1.0",
        )
        session.flush()
        for payment_index, ratio in enumerate((Decimal("0.50"), Decimal("0.30")), start=1):
            _upsert(
                session,
                Payment,
                f"payment-{index + 1:02d}-{payment_index}",
                contract_id=contract.id,
                payment_reference=f"PAY-2026-{index + 1:03d}-{payment_index}",
                payment_date=date(2026, min((index % 6) + payment_index + 1, 12), 15),
                amount=amount * ratio,
                status="PAID",
            )


def _seed_evaluations(session: Session) -> None:
    supplier_ids = [row[0] for row in SUPPLIERS]
    product_ids = [row[0] for row in PRODUCTS]
    scores = (94, 91, 88, 86, 84, 90, 87, 85, 89, 82)
    departments = ("dept-data", "dept-tech", "dept-risk", "dept-procurement")
    for index, (supplier_id, score) in enumerate(zip(supplier_ids, scores, strict=True)):
        for cycle, (evaluation_date, delta) in enumerate(
            ((date(2025, 12, 15), -2), (date(2026, 5, 20), 0)),
            start=1,
        ):
            _upsert(
                session,
                Evaluation,
                f"evaluation-{index + 1:02d}-{cycle}",
                supplier_id=supplier_id,
                product_id=product_ids[index % len(product_ids)],
                department_id=departments[index % len(departments)],
                data_source_id="source-erp",
                evaluation_date=evaluation_date,
                overall_score=float(score + delta),
                technical_score=float(score + 2 + delta),
                delivery_score=float(score - 3 + delta),
                service_score=float(score - 1 + delta),
                source_version=f"2026.{cycle}",
            )


def seed_business_data(session: Session) -> SeedSummary:
    _seed_reference_data(session)
    _seed_aliases(session)
    _seed_metrics(session)
    _seed_relationships(session)
    _seed_contracts_and_payments(session)
    _seed_evaluations(session)
    session.commit()

    categories = session.scalar(select(func.count(func.distinct(ProductService.category)))) or 0
    return SeedSummary(
        suppliers=session.scalar(select(func.count(Supplier.id))) or 0,
        product_categories=categories,
        departments=session.scalar(select(func.count(Department.id))) or 0,
        contracts=session.scalar(select(func.count(Contract.id))) or 0,
        payments=session.scalar(select(func.count(Payment.id))) or 0,
        evaluations=session.scalar(select(func.count(Evaluation.id))) or 0,
    )
