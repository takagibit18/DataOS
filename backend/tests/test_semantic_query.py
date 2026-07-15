from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.domain.contracts import Aggregation, QueryFilter, SemanticQueryPlan, SortDirection
from app.domain.models import Base
from app.normalization.rules import RuleCatalog
from app.normalization.service import Normalizer
from app.semantic_layer.catalog import SemanticCatalog
from app.storage.seed import seed_business_data
from app.structured_query.compiler import SafeSQLCompiler
from app.structured_query.executor import ReadOnlyExecutor
from app.structured_query.parser import LocalSemanticParser, SemanticParseError
from app.structured_query.validator import QueryPlanValidationError, QueryPlanValidator

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def catalog() -> SemanticCatalog:
    return SemanticCatalog.from_yaml(ROOT / "configs" / "semantic_layer.yml")


@pytest.fixture(scope="module")
def parser(catalog: SemanticCatalog) -> LocalSemanticParser:
    normalizer = Normalizer(RuleCatalog.from_yaml(ROOT / "configs" / "normalization.yml"))
    return LocalSemanticParser(catalog, normalizer)


@pytest.fixture
def seeded_engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        seed_business_data(session)
    yield engine
    engine.dispose()


def test_top_suppliers_in_first_half_2026(parser: LocalSemanticParser) -> None:
    plan = parser.parse("2026年上半年综合评分最高的三家供应商是谁？")

    assert plan.metric == "overall_score"
    assert plan.aggregation is Aggregation.AVG
    assert plan.dimensions == ["supplier"]
    assert plan.time_range is not None
    assert plan.time_range.start == date(2026, 1, 1)
    assert plan.time_range.end == date(2026, 6, 30)
    assert plan.order_by is not None
    assert plan.order_by.direction is SortDirection.DESC
    assert plan.limit == 3


def test_average_technical_score_by_supplier(parser: LocalSemanticParser) -> None:
    plan = parser.parse("各供应商的平均技术评分是多少？")

    assert plan.metric == "technical_score"
    assert plan.aggregation is Aggregation.AVG
    assert plan.dimensions == ["supplier"]


def test_highest_contract_department(parser: LocalSemanticParser) -> None:
    plan = parser.parse("哪个部门的合同总金额最高？")

    assert plan.metric == "contract_amount"
    assert plan.aggregation is Aggregation.SUM
    assert plan.dimensions == ["department"]
    assert plan.limit == 1


def test_supplier_alias_becomes_canonical_filter(parser: LocalSemanticParser) -> None:
    plan = parser.parse("Stellar Data 的合同金额是多少？")

    assert QueryFilter(field="supplier_id", value="supplier-stellar") in plan.filters
    assert "Stellar Data" not in str(plan.model_dump())


def test_product_category_supplier_count(parser: LocalSemanticParser) -> None:
    plan = parser.parse("各产品类别的供应商数量是多少？")

    assert plan.metric == "supplier_count"
    assert plan.aggregation is Aggregation.COUNT
    assert plan.dimensions == ["product_category"]


def test_parser_requests_clarification_for_unknown_metric(parser: LocalSemanticParser) -> None:
    with pytest.raises(SemanticParseError, match="指标"):
        parser.parse("帮我看看情况怎么样")


def test_validator_rejects_unsupported_dimension(catalog: SemanticCatalog) -> None:
    validator = QueryPlanValidator(catalog, max_limit=100)
    plan = SemanticQueryPlan(
        metric="contract_amount",
        aggregation="SUM",
        dimensions=["product_category"],
    )

    with pytest.raises(QueryPlanValidationError, match="dimension"):
        validator.validate(plan)


def test_compiler_uses_bound_parameters(
    parser: LocalSemanticParser,
    catalog: SemanticCatalog,
) -> None:
    plan = parser.parse("星海数科的合同金额是多少？")

    compiled = SafeSQLCompiler(catalog).compile(plan)

    assert ":supplier_id" in compiled.sql
    assert compiled.params["supplier_id"] == "supplier-stellar"
    assert "星海数科" not in compiled.sql
    assert compiled.sql.startswith("SELECT")


def test_structured_execution_returns_real_top_suppliers(
    parser: LocalSemanticParser,
    catalog: SemanticCatalog,
    seeded_engine,
) -> None:
    plan = parser.parse("2026年上半年综合评分最高的三家供应商是谁？")
    compiled = SafeSQLCompiler(catalog).compile(plan)

    result = ReadOnlyExecutor(seeded_engine, max_rows=100, timeout_ms=1000).execute(compiled)

    assert [row["supplier"] for row in result.rows] == [
        "星海数据科技有限公司",
        "云岚智算有限公司",
        "蓝穹安全科技有限公司",
    ]
    assert result.rows[0]["overall_score"] == pytest.approx(94.0)
    assert result.execution_ms >= 0


def test_structured_execution_finds_highest_contract_department(
    parser: LocalSemanticParser,
    catalog: SemanticCatalog,
    seeded_engine,
) -> None:
    plan = parser.parse("哪个部门的合同总金额最高？")
    compiled = SafeSQLCompiler(catalog).compile(plan)

    result = ReadOnlyExecutor(seeded_engine).execute(compiled)

    assert result.rows == [
        {
            "department_id": "dept-tech",
            "department": "技术创新部",
            "contract_amount": 74000000,
        }
    ]


def test_structured_execution_filters_supplier_alias(
    parser: LocalSemanticParser,
    catalog: SemanticCatalog,
    seeded_engine,
) -> None:
    plan = parser.parse("Stellar Data 的合同金额是多少？")

    result = ReadOnlyExecutor(seeded_engine).execute(SafeSQLCompiler(catalog).compile(plan))

    assert result.rows[0]["contract_amount"] == 18000000
