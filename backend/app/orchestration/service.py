from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Any

from app.domain.contracts import (
    LatencyBreakdown,
    QueryMode,
    QueryResponse,
    SemanticQueryPlan,
    StructuredResult,
)
from app.generation.providers import AnswerGenerator
from app.orchestration.router import QueryRouter
from app.retrieval.service import HybridRetriever, RetrievalStrategy
from app.semantic_layer.catalog import SemanticCatalog
from app.structured_query.compiler import CompiledQuery, SafeSQLCompiler
from app.structured_query.executor import ReadOnlyExecutor
from app.structured_query.parser import LocalSemanticParser, SemanticParseError
from app.structured_query.validator import QueryPlanValidationError


class QueryOrchestrator:
    def __init__(
        self,
        *,
        router: QueryRouter,
        parser: LocalSemanticParser,
        compiler: SafeSQLCompiler,
        executor: ReadOnlyExecutor,
        retriever: HybridRetriever,
        generator: AnswerGenerator,
        semantic_catalog: SemanticCatalog,
        retrieval_top_k: int = 5,
        retrieval_strategy: RetrievalStrategy = "hybrid",
    ) -> None:
        self.router = router
        self.parser = parser
        self.compiler = compiler
        self.executor = executor
        self.retriever = retriever
        self.generator = generator
        self.semantic_catalog = semantic_catalog
        self.retrieval_top_k = retrieval_top_k
        self.retrieval_strategy = retrieval_strategy

    def query(self, question: str) -> QueryResponse:
        started = time.perf_counter()
        stages: dict[str, float] = {}
        route_started = time.perf_counter()
        decision = self.router.route(question)
        stages["route"] = self._elapsed(route_started)

        if decision.mode is QueryMode.CLARIFICATION:
            return self._finish(
                QueryResponse(
                    answer="请明确要查询的指标（如综合评分、合同金额或供应商数量）。",
                    query_mode=QueryMode.CLARIFICATION,
                    confidence=decision.confidence,
                    no_answer_reason=decision.reasons[0],
                ),
                started,
                stages,
            )
        if decision.mode is QueryMode.NO_ANSWER:
            return self._finish(
                self._no_answer(decision.reasons[0]),
                started,
                stages,
            )

        try:
            if decision.mode is QueryMode.STRUCTURED:
                response = self._structured(question, stages)
            elif decision.mode is QueryMode.UNSTRUCTURED:
                response = self._unstructured(question, stages)
            else:
                response = self._hybrid(question, stages)
        except (SemanticParseError, QueryPlanValidationError) as error:
            response = QueryResponse(
                answer=f"请补充或确认查询指标：{error}",
                query_mode=QueryMode.CLARIFICATION,
                confidence=0.4,
                no_answer_reason=str(error),
            )
        return self._finish(response, started, stages)

    def _structured(self, question: str, stages: dict[str, float]) -> QueryResponse:
        plan, compiled, result = self._execute_structured(question, stages)
        if not result.rows:
            response = self._no_answer("结构化查询没有返回数据。")
            response.semantic_query_plan = plan
            response.generated_sql = compiled.sql
            response.sql_parameters = compiled.params
            response.structured_result = result
            return response
        return QueryResponse(
            answer=self._format_structured(plan, result),
            query_mode=QueryMode.STRUCTURED,
            confidence=0.95,
            structured_result=result,
            semantic_query_plan=plan,
            generated_sql=compiled.sql,
            sql_parameters=compiled.params,
        )

    def _unstructured(self, question: str, stages: dict[str, float]) -> QueryResponse:
        retrieval_started = time.perf_counter()
        hits = self.retriever.search(
            question,
            None,
            self.retrieval_strategy,
            self.retrieval_top_k,
        )
        stages["retrieve"] = self._elapsed(retrieval_started)
        generation_started = time.perf_counter()
        generated = self.generator.generate(question, hits)
        stages["generate"] = self._elapsed(generation_started)
        if generated.no_answer_reason is not None:
            response = self._no_answer(generated.no_answer_reason)
            response.retrieved_chunks = hits
            response.warnings = generated.warnings
            return response
        return QueryResponse(
            answer=generated.answer,
            query_mode=QueryMode.UNSTRUCTURED,
            confidence=generated.confidence,
            citations=generated.citations,
            retrieved_chunks=hits,
            warnings=generated.warnings,
        )

    def _hybrid(self, question: str, stages: dict[str, float]) -> QueryResponse:
        plan, compiled, result = self._execute_structured(question, stages)
        if not result.rows:
            response = self._no_answer("混合查询的结构化阶段没有返回实体。")
            return self._attach_structured(response, plan, compiled, result)

        filters = self._directed_filters(result.rows[0])
        retrieval_started = time.perf_counter()
        hits = self.retriever.search(
            question,
            filters or None,
            self.retrieval_strategy,
            self.retrieval_top_k,
        )
        stages["retrieve"] = self._elapsed(retrieval_started)
        generation_started = time.perf_counter()
        generated = self.generator.generate(question, hits)
        stages["generate"] = self._elapsed(generation_started)
        if generated.no_answer_reason is not None:
            response = self._no_answer(generated.no_answer_reason)
            response.retrieved_chunks = hits
            response.warnings = generated.warnings
            return self._attach_structured(response, plan, compiled, result)

        structured_answer = self._format_structured(plan, result)
        response = QueryResponse(
            answer=f"结构化结果：{structured_answer} 文档证据：{generated.answer}",
            query_mode=QueryMode.HYBRID,
            confidence=min(0.95, (0.95 + generated.confidence) / 2),
            citations=generated.citations,
            retrieved_chunks=hits,
            warnings=generated.warnings,
        )
        return self._attach_structured(response, plan, compiled, result)

    def _execute_structured(
        self,
        question: str,
        stages: dict[str, float],
    ) -> tuple[SemanticQueryPlan, CompiledQuery, StructuredResult]:
        parse_started = time.perf_counter()
        plan = self.parser.parse(question)
        stages["semantic_parse"] = self._elapsed(parse_started)
        compile_started = time.perf_counter()
        compiled = self.compiler.compile(plan)
        stages["sql_compile"] = self._elapsed(compile_started)
        execute_started = time.perf_counter()
        result = self.executor.execute(compiled)
        stages["sql_execute"] = self._elapsed(execute_started)
        return plan, compiled, result

    def _format_structured(
        self,
        plan: SemanticQueryPlan,
        result: StructuredResult,
    ) -> str:
        metric = self.semantic_catalog.metric(plan.metric)
        statements: list[str] = []
        for row in result.rows:
            label_values = [
                str(value)
                for key, value in row.items()
                if key != plan.metric and not key.endswith("_id")
            ]
            label = " / ".join(label_values) if label_values else "筛选范围"
            statements.append(f"{label}的{metric.display_name}为{row[plan.metric]}")
        return "；".join(statements) + "。"

    @staticmethod
    def _directed_filters(row: Mapping[str, Any]) -> dict[str, str]:
        filters: dict[str, str] = {}
        for field in ("supplier_id", "product_id", "department_id"):
            value = row.get(field)
            if value is not None:
                filters[field] = str(value)
        return filters

    @staticmethod
    def _attach_structured(
        response: QueryResponse,
        plan: SemanticQueryPlan,
        compiled: CompiledQuery,
        result: StructuredResult,
    ) -> QueryResponse:
        response.semantic_query_plan = plan
        response.generated_sql = compiled.sql
        response.sql_parameters = compiled.params
        response.structured_result = result
        return response

    @staticmethod
    def _no_answer(reason: str) -> QueryResponse:
        return QueryResponse(
            answer="现有数据和文档中没有足够证据回答该问题。",
            query_mode=QueryMode.NO_ANSWER,
            confidence=0,
            no_answer_reason=reason,
        )

    @staticmethod
    def _elapsed(started: float) -> float:
        return (time.perf_counter() - started) * 1000

    @classmethod
    def _finish(
        cls,
        response: QueryResponse,
        started: float,
        stages: dict[str, float],
    ) -> QueryResponse:
        response.latency = LatencyBreakdown(
            total_ms=cls._elapsed(started),
            stages=stages,
        )
        return response
