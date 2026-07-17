from __future__ import annotations

import pytest

from app.domain.contracts import QueryMode
from app.orchestration.router import QueryRouter


@pytest.mark.parametrize(
    ("question", "mode"),
    [
        ("各供应商平均技术评分是多少？", QueryMode.STRUCTURED),
        ("哪个部门的合同总金额最高？", QueryMode.STRUCTURED),
        ("星海数科产品有什么独特优势？", QueryMode.UNSTRUCTURED),
        ("测试报告中的兼容性风险是什么？", QueryMode.UNSTRUCTURED),
        ("综合评分最高的供应商主要技术短板是什么？", QueryMode.HYBRID),
        ("合同金额最高的供应商有哪些交付风险？", QueryMode.HYBRID),
        ("各供应商表现怎么样？", QueryMode.CLARIFICATION),
        ("帮我看看", QueryMode.NO_ANSWER),
    ],
)
def test_router_selects_distinct_chains(question: str, mode: QueryMode) -> None:
    decision = QueryRouter().route(question)

    assert decision.mode is mode
    assert decision.reasons
    assert 0 <= decision.confidence <= 1


def test_empty_question_requests_clarification() -> None:
    assert QueryRouter().route("   ").mode is QueryMode.CLARIFICATION
