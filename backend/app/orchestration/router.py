from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.contracts import QueryMode


class RouteDecision(BaseModel):
    mode: QueryMode
    reasons: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class QueryRouter:
    """Transparent rule router for offline structured, RAG and hybrid queries."""

    metric_terms = (
        "综合评分",
        "综合得分",
        "技术评分",
        "交付评分",
        "合同金额",
        "合同总金额",
        "合同总额",
        "付款金额",
        "供应商数量",
        "供应商数",
    )
    statistic_terms = ("平均", "最高", "最低", "最多", "最少", "合计", "总额", "排名")
    evidence_terms = (
        "优势",
        "短板",
        "风险",
        "报告",
        "条款",
        "能力",
        "整改",
        "兼容",
        "原因",
        "专利",
        "编号",
        "文档",
    )
    entity_terms = ("供应商", "部门", "产品", "星海", "云岚")

    def route(self, question: str) -> RouteDecision:
        text = question.strip()
        if not text:
            return RouteDecision(
                mode=QueryMode.CLARIFICATION,
                reasons=["问题为空，需要补充查询目标和指标。"],
                confidence=1,
            )
        metric_hits = [term for term in self.metric_terms if term in text]
        statistic_hits = [term for term in self.statistic_terms if term in text]
        evidence_hits = [term for term in self.evidence_terms if term in text]
        has_structured = bool(metric_hits)
        has_evidence = bool(evidence_hits)
        if has_structured and has_evidence:
            return RouteDecision(
                mode=QueryMode.HYBRID,
                reasons=["同时识别到统计指标和文档证据意图。"],
                confidence=0.95,
            )
        if has_structured:
            return RouteDecision(
                mode=QueryMode.STRUCTURED,
                reasons=["识别到受语义层支持的业务指标。"],
                confidence=0.96 if statistic_hits else 0.9,
            )
        if has_evidence:
            return RouteDecision(
                mode=QueryMode.UNSTRUCTURED,
                reasons=["识别到需要文档证据的描述性问题。"],
                confidence=0.9,
            )
        if any(term in text for term in self.entity_terms):
            return RouteDecision(
                mode=QueryMode.CLARIFICATION,
                reasons=["识别到业务实体，但缺少明确指标或证据主题。"],
                confidence=0.9,
            )
        return RouteDecision(
            mode=QueryMode.NO_ANSWER,
            reasons=["问题未命中当前系统支持的指标或文档主题。"],
            confidence=0.85,
        )
