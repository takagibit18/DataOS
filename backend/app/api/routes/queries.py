from __future__ import annotations

import time

from fastapi import APIRouter, Request

from app.api.dependencies import ServicesDep, SessionDep
from app.api.errors import ApiError, trace_id_for
from app.api.schemas import QueryRequest, RagQueryRequest
from app.domain.contracts import LatencyBreakdown, QueryMode, QueryResponse
from app.generation.extractive import ExtractiveAnswerGenerator
from app.structured_query.parser import SemanticParseError

router = APIRouter(tags=["query"])


@router.post("/query", response_model=QueryResponse)
def query(
    payload: QueryRequest,
    request: Request,
    services: ServicesDep,
    session: SessionDep,
) -> QueryResponse:
    response = services.orchestrator(session).query(payload.question)
    response.trace_id = trace_id_for(request)
    return response


@router.post("/query/structured", response_model=QueryResponse)
def structured_query(
    payload: QueryRequest,
    request: Request,
    services: ServicesDep,
    session: SessionDep,
) -> QueryResponse:
    orchestrator = services.orchestrator(session)
    try:
        plan = orchestrator.parser.parse(payload.question)
        compiled = orchestrator.compiler.compile(plan)
        result = orchestrator.executor.execute(compiled)
    except SemanticParseError as error:
        raise ApiError(422, "SEMANTIC_PARSE_ERROR", str(error), {}) from error
    if not result.rows:
        response = QueryResponse(
            answer="结构化查询没有返回数据。",
            query_mode=QueryMode.NO_ANSWER,
            confidence=0,
            structured_result=result,
            semantic_query_plan=plan,
            generated_sql=compiled.sql,
            sql_parameters=compiled.params,
            no_answer_reason="结构化查询结果为空。",
        )
    else:
        response = QueryResponse(
            answer=orchestrator._format_structured(plan, result),
            query_mode=QueryMode.STRUCTURED,
            confidence=0.95,
            structured_result=result,
            semantic_query_plan=plan,
            generated_sql=compiled.sql,
            sql_parameters=compiled.params,
        )
    response.trace_id = trace_id_for(request)
    return response


@router.post("/query/rag", response_model=QueryResponse)
def rag_query(
    payload: RagQueryRequest,
    request: Request,
    services: ServicesDep,
    session: SessionDep,
) -> QueryResponse:
    started = time.perf_counter()
    retrieve_started = time.perf_counter()
    hits = services.retriever(session).search(
        payload.question,
        payload.filters,
        payload.strategy,
        payload.top_k,
    )
    retrieve_ms = (time.perf_counter() - retrieve_started) * 1000
    generation_started = time.perf_counter()
    generated = ExtractiveAnswerGenerator().generate(payload.question, hits)
    generate_ms = (time.perf_counter() - generation_started) * 1000
    mode = QueryMode.NO_ANSWER if generated.no_answer_reason else QueryMode.UNSTRUCTURED
    response = QueryResponse(
        answer=generated.answer,
        query_mode=mode,
        confidence=generated.confidence,
        citations=generated.citations,
        retrieved_chunks=hits,
        warnings=generated.warnings,
        no_answer_reason=generated.no_answer_reason,
        trace_id=trace_id_for(request),
        latency=LatencyBreakdown(
            total_ms=(time.perf_counter() - started) * 1000,
            stages={"retrieve": retrieve_ms, "generate": generate_ms},
        ),
    )
    return response
