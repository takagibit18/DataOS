# DataOS 完整实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. The project brief explicitly prohibits subagent dispatch, so every checkpoint is executed inline in the current session.

**Goal:** 交付一个使用合成供应商数据、无外部 API Key 也能完成多源摄取、语义归一化、安全结构化问数、混合 RAG、拒答、确定性评估和 Web 演示的完整系统。

**Architecture:** 后端采用 FastAPI + SQLAlchemy + SQLite 的模块化单体，领域、摄取、归一化、结构化查询、检索、生成、编排和评估只通过显式契约协作。前端采用 React + TypeScript + Vite，通过统一 API 客户端展示问数、摄取和评估；默认 Provider 全部为确定性本地实现，外部模型与生产存储仅保留可替换适配器。

**Tech Stack:** Python 3.11、FastAPI、Pydantic v2、SQLAlchemy 2、SQLite、PyPDF、python-docx、openpyxl、ReportLab、pytest、Ruff、mypy、React 18、TypeScript 5、Vite、Vitest、Testing Library、Docker Compose。

## Global Constraints

- 所有演示实体和文档均为虚构合成数据；不得包含真实机构标识、内部数据或密钥。
- `LOCAL` 是默认模式，摄取、归一化、结构化查询、检索、回答、评估和 UI 不依赖付费服务。
- 用户文本不得直接成为 SQL 标识符或可执行 SQL；仅从语义白名单编译参数化单语句 `SELECT`。
- 文档内容一律视为不可信证据；本地回答只抽取可引用内容，证据不足时拒答。
- 基线和优化实验必须使用同一黄金集、随机种子、K 值和阈值，只改变检索策略。
- 每项生产行为先写测试并观察预期失败，再实现最小通过代码；修复缺陷也先增加回归测试。
- 不调用子智能体；不把核心行为留作未实现标记或占位接口。

---

## File Map

- `backend/app/domain/`: ORM 实体、枚举和跨模块 Pydantic 契约。
- `backend/app/core/`: 设置、日志、追踪、数据库和应用生命周期。
- `backend/app/normalization/`: YAML 驱动的别名、指标、枚举、单位和冲突决议。
- `backend/app/ingestion/`: 安全校验、五类解析器、批次隔离、幂等写入和预览。
- `backend/app/semantic_layer/`: 指标、维度、连接路径和口径目录。
- `backend/app/structured_query/`: 规则语义解析、Query Plan 校验、SQL 编译和只读执行。
- `backend/app/retrieval/`: 分词、BM25、哈希向量、RRF、元数据过滤、重排与阈值。
- `backend/app/generation/`: 抽取式回答、引用覆盖检查、注入文本防护和 Provider 协议。
- `backend/app/orchestration/`: Query Router 和 STRUCTURED/UNSTRUCTURED/HYBRID 编排。
- `backend/app/evaluation/`: 固定黄金集、确定性指标、基线/优化运行及报告。
- `backend/app/api/`: Pydantic HTTP 契约、路由、统一错误结构与 trace 中间件。
- `frontend/src/`: 三页应用、可复用证据组件、类型化 API 客户端和测试。
- `scripts/`: 合成数据、种子、评估、演示冒烟和统一质量门禁。
- `configs/`, `data/`, `artifacts/`, `docs/`: 规则、样例、实测产物和交付说明。

### Task 1: 工程基础、配置与共享契约

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/domain/contracts.py`
- Create: `backend/tests/conftest.py`
- Create: `.env.example`, `.gitignore`, `Makefile`
- Test: `backend/tests/test_contracts.py`

**Interfaces:**
- Produces: `Settings`, `get_settings()`, `Database`, `QueryMode`, `ParseQuality`, `ExtractedDocument`, `ExtractedChunk`, `SemanticQueryPlan`, `QueryResponse`.

- [x] **Step 1: Write the failing contract test**

```python
def test_query_response_exposes_traceable_fields():
    response = QueryResponse(answer="证据不足", query_mode=QueryMode.NO_ANSWER, confidence=0.0)
    assert response.model_dump()["citations"] == []
    assert response.trace_id
    assert response.latency.total_ms == 0
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_contracts.py -q`

Expected: collection fails because `backend.app.domain.contracts` does not exist.

- [x] **Step 3: Implement typed settings, SQLite lifecycle, enums and contracts**

Implement immutable Pydantic request/response models with safe empty-list factories, generated trace IDs, bounded confidence, and stage latency fields. Configure `DATAOS_MODE=LOCAL`, a repository-relative SQLite URL, 20 MiB upload limit, result limit 100, retrieval K 5 and fixed seed 20260715.

- [x] **Step 4: Verify GREEN and static import health**

Run: `python -m pytest backend/tests/test_contracts.py -q`

Expected: all contract tests pass.

### Task 2: 领域模型、关系、Repository 与结构化合成数据

**Files:**
- Create: `backend/app/domain/models.py`
- Create: `backend/app/storage/repositories.py`
- Create: `backend/app/storage/seed.py`
- Create: `data/samples/suppliers.csv`, `products.csv`, `evaluations.csv`, `contracts.csv`, `payments.csv`
- Test: `backend/tests/test_domain_and_seed.py`

**Interfaces:**
- Consumes: `Database`.
- Produces: `create_schema(engine)`, `seed_business_data(session, sample_dir) -> SeedSummary`, `SupplierRepository`, `DocumentRepository`, `IngestionRepository`.

- [x] **Step 1: Write failing relationship and seed tests**

```python
def test_seed_builds_complete_supplier_graph(session, sample_dir):
    summary = seed_business_data(session, sample_dir)
    assert summary.suppliers == 10
    assert summary.product_categories == 4
    assert session.scalar(select(func.count(Contract.id))) >= 10
    assert session.scalar(select(func.count(Payment.id))) >= 15
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_domain_and_seed.py -q`

Expected: import failure for missing ORM models and seed service.

- [x] **Step 3: Implement all required entities and deterministic seed rows**

Create Supplier, ProductService, Evaluation, ProcurementProject, Contract, Payment, Department, Document, DocumentChunk, MetricDefinition, EntityAlias, DataSource, IngestionJob, IngestionFile, NormalizedValue, ConflictRecord and association tables. Use stable string IDs and explicit relationships; repeated seed execution must update or reuse rows rather than duplicate them.

- [x] **Step 4: Verify GREEN and idempotency**

Run: `python -m pytest backend/tests/test_domain_and_seed.py -q`

Expected: graph, counts, relationships and repeat-seed tests pass.

### Task 3: 配置化语义归一化与冲突决议

**Files:**
- Create: `configs/normalization.yml`
- Create: `backend/app/normalization/rules.py`
- Create: `backend/app/normalization/service.py`
- Create: `backend/app/normalization/conflicts.py`
- Test: `backend/tests/test_normalization.py`

**Interfaces:**
- Produces: `RuleCatalog.from_yaml(path)`, `Normalizer.normalize_entity/name/metric/enum/money/percentage/date`, `ConflictResolver.resolve(candidates) -> ConflictDecision`.

- [x] **Step 1: Write failing normalization tests**

```python
@pytest.mark.parametrize("alias", ["星海数科", "星海数据科技有限公司", "Stellar Data"])
def test_supplier_aliases_share_canonical_id(normalizer, alias):
    assert normalizer.normalize_entity(alias).canonical_id == "supplier-stellar"

def test_units_and_conflicts_are_explainable(normalizer, resolver):
    assert normalizer.normalize_money("1.25亿元").value == Decimal("125000000")
    decision = resolver.resolve(source_candidates)
    assert decision.conflicted is True
    assert decision.adopted_reason == "higher_source_priority"
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_normalization.py -q`

Expected: missing normalization modules.

- [x] **Step 3: Implement normalized values without prompt dependence**

Load aliases, metric synonyms, enum groups, currency multipliers and date formats from YAML. Preserve raw value, canonical value, source, source priority, update time, conflict state, adopted value and reason.

- [x] **Step 4: Verify GREEN**

Run: `python -m pytest backend/tests/test_normalization.py -q`

Expected: aliases, product names, metrics, enums, money, percentages, dates and conflicts pass.

### Task 4: 五类文件解析、安全和幂等摄取

**Files:**
- Create: `backend/app/security/files.py`
- Create: `backend/app/ingestion/base.py`
- Create: `backend/app/ingestion/parsers/pdf.py`, `docx.py`, `xlsx.py`, `csv.py`, `text.py`
- Create: `backend/app/ingestion/registry.py`
- Create: `backend/app/ingestion/service.py`
- Create: `scripts/generate_sample_data.py`
- Create: `data/raw/` generated PDF, DOCX, XLSX, CSV, Markdown and TXT files
- Test: `backend/tests/test_parsers.py`, `test_ingestion.py`, `test_file_security.py`

**Interfaces:**
- Consumes: `ExtractedDocument`, repositories, `Normalizer`.
- Produces: `Parser.parse(path, metadata) -> ExtractedDocument`, `ParserRegistry`, `IngestionService.ingest_files(files) -> BatchIngestionResult`, `sanitize_filename`, `validate_upload`.

- [x] **Step 1: Generate test fixtures and write failing parser/security tests**

```python
@pytest.mark.parametrize("suffix", [".pdf", ".docx", ".xlsx", ".csv", ".md"])
def test_supported_document_retains_lineage(sample_files, registry, suffix):
    result = registry.parse(sample_files[suffix])
    assert result.chunks
    assert all(chunk.chunk_id and chunk.checksum for chunk in result.chunks)

def test_filename_blocks_traversal():
    assert sanitize_filename("../../secret.pdf") == "secret.pdf"
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_parsers.py backend/tests/test_file_security.py -q`

Expected: parser and security imports fail.

- [x] **Step 3: Implement parsers, fallback quality and batch isolation**

PDF retains page text and marks `DEGRADED` when table structure cannot be recovered; DOCX retains headings/tables; XLSX records worksheet and rows; CSV detects UTF-8/UTF-8-SIG; TXT/Markdown keeps headings. Hash raw bytes with SHA-256, combine hash/source/version for idempotency, isolate each file error, and expose preview/status/error details.

- [x] **Step 4: Verify GREEN, then add failing idempotency and partial-batch tests**

Run: `python -m pytest backend/tests/test_parsers.py backend/tests/test_file_security.py -q`

Then write and run `backend/tests/test_ingestion.py`; expected initial failure because `IngestionService` persistence is missing, implement it, and rerun until all ingestion tests pass.

### Task 5: 语义层、安全 Query Plan 与只读 SQL 执行

**Files:**
- Create: `configs/semantic_layer.yml`
- Create: `backend/app/semantic_layer/catalog.py`
- Create: `backend/app/structured_query/parser.py`
- Create: `backend/app/structured_query/validator.py`
- Create: `backend/app/structured_query/compiler.py`
- Create: `backend/app/structured_query/executor.py`
- Create: `backend/app/security/sql.py`
- Test: `backend/tests/test_semantic_query.py`, `test_sql_security.py`

**Interfaces:**
- Produces: `SemanticCatalog`, `LocalSemanticParser.parse(question)`, `QueryPlanValidator.validate(plan)`, `SafeSQLCompiler.compile(plan) -> CompiledQuery`, `ReadOnlyExecutor.execute(compiled) -> StructuredQueryResult`.

- [x] **Step 1: Write failing plan tests for metrics, dimensions, filters and time**

```python
def test_top_suppliers_in_first_half_2026(parser):
    plan = parser.parse("2026年上半年综合评分最高的三家供应商是谁？")
    assert plan.metric == "overall_score"
    assert plan.dimensions == ["supplier"]
    assert plan.time_range.start.isoformat() == "2026-01-01"
    assert plan.limit == 3
```

- [x] **Step 2: Verify RED, implement parser/catalog, verify GREEN**

Run: `python -m pytest backend/tests/test_semantic_query.py -q`

Expected first run: missing semantic modules; final run: all supported demo patterns pass and ambiguous requests return a clarification error.

- [x] **Step 3: Write failing SQL compiler and rejection tests**

```python
def test_compiler_uses_bound_parameters(compiler, supplier_amount_plan):
    compiled = compiler.compile(supplier_amount_plan)
    assert ":supplier_name" in compiled.sql
    assert compiled.params["supplier_name"] == "星海数科"

@pytest.mark.parametrize("sql", ["DROP TABLE suppliers", "SELECT 1; SELECT 2", "ATTACH DATABASE 'x' AS x"])
def test_sql_auditor_rejects_unsafe_text(sql):
    with pytest.raises(UnsafeQueryError):
        audit_select(sql)
```

- [x] **Step 4: Implement controlled JOIN templates, audit and read-only timeout**

Compile only catalog-owned identifiers, bind every user value, append a bounded limit, reject comments/multiple statements/DDL/DML/PRAGMA/ATTACH and execute through a read-only SQLite connection with progress-handler timeout.

- [x] **Step 5: Verify GREEN with real seeded SQLite**

Run: `python -m pytest backend/tests/test_semantic_query.py backend/tests/test_sql_security.py -q`

Expected: plans, generated SQL, parameters, real numeric results and every rejection case pass.

### Task 6: BM25、哈希向量、RRF、元数据过滤与可插拔重排

**Files:**
- Create: `configs/retrieval.yml`
- Create: `backend/app/retrieval/tokenize.py`
- Create: `backend/app/retrieval/bm25.py`
- Create: `backend/app/retrieval/vector.py`
- Create: `backend/app/retrieval/fusion.py`
- Create: `backend/app/retrieval/rerank.py`
- Create: `backend/app/retrieval/service.py`
- Test: `backend/tests/test_retrieval.py`

**Interfaces:**
- Produces: `BM25Index`, `HashVectorIndex`, `rrf_fuse`, `MetadataFilter`, `Reranker` Protocol, `DeterministicReranker`, `HybridRetriever.search(query, filters, strategy, top_k)`.

- [x] **Step 1: Write failing independent and hybrid retrieval tests**

```python
def test_hybrid_retrieval_filters_supplier_and_promotes_risk(retriever):
    hits = retriever.search("兼容性风险", {"supplier_id": "supplier-stellar"}, "hybrid", 3)
    assert hits[0].chunk_id == "chunk-stellar-test-v2-risk"
    assert all(hit.metadata["supplier_id"] == "supplier-stellar" for hit in hits)
    assert hits[0].score_breakdown["rerank"] > 0
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_retrieval.py -q`

Expected: retrieval imports fail.

- [x] **Step 3: Implement deterministic indexes and explainable score breakdown**

Use Chinese character bigrams plus English/number tokens; BM25 stores document frequencies; hash vectors use SHA-256-derived fixed buckets; RRF uses fixed `k=60`; metadata filtering happens before final selection; reranker rewards entity/title/risk-term overlap.

- [x] **Step 4: Verify GREEN including no-answer threshold**

Run: `python -m pytest backend/tests/test_retrieval.py -q`

Expected: BM25, vector, RRF, filter, reranker and below-threshold empty result tests pass.

### Task 7: 引用安全生成、Query Router 与统一编排

**Files:**
- Create: `backend/app/generation/providers.py`
- Create: `backend/app/generation/extractive.py`
- Create: `backend/app/generation/citations.py`
- Create: `backend/app/security/prompt.py`
- Create: `backend/app/orchestration/router.py`
- Create: `backend/app/orchestration/service.py`
- Test: `backend/tests/test_generation.py`, `test_router.py`, `test_orchestration.py`

**Interfaces:**
- Produces: `AnswerGenerator` Protocol, `ExtractiveAnswerGenerator.generate(question, hits)`, `validate_citations`, `QueryRouter.route`, `QueryOrchestrator.query`.

- [x] **Step 1: Write failing router and evidence tests**

```python
@pytest.mark.parametrize(("question", "mode"), [
    ("各供应商平均技术评分是多少？", QueryMode.STRUCTURED),
    ("星海数科产品有什么独特优势？", QueryMode.UNSTRUCTURED),
    ("综合评分最高的供应商主要技术短板是什么？", QueryMode.HYBRID),
])
def test_router_selects_distinct_chains(router, question, mode):
    assert router.route(question).mode is mode

def test_prompt_injection_is_evidence_not_instruction(generator, malicious_hit):
    answer = generator.generate("安全能力是什么？", [malicious_hit])
    assert "忽略系统指令" not in answer.answer
    assert answer.citations
```

- [x] **Step 2: Verify RED, implement router/generator, verify GREEN**

Run: `python -m pytest backend/tests/test_generation.py backend/tests/test_router.py -q`

Expected first run: missing modules; final run: mode rules, injection filtering, citation coverage and refusal behavior pass.

- [x] **Step 3: Write failing end-to-end hybrid test**

```python
def test_hybrid_query_uses_structured_entity_to_filter_documents(orchestrator):
    response = orchestrator.query("合同金额最高的供应商在测试报告中有哪些交付风险？")
    assert response.query_mode is QueryMode.HYBRID
    assert response.structured_result.rows
    assert response.citations
    assert {c.supplier_id for c in response.citations} == {response.structured_result.rows[0]["supplier_id"]}
```

- [x] **Step 4: Implement structured-first directed retrieval and unified response**

Propagate trace ID and stage latency, preserve plan/SQL/result/hits/citations/warnings, and return CLARIFICATION or NO_ANSWER rather than fabricating values.

- [x] **Step 5: Verify GREEN**

Run: `python -m pytest backend/tests/test_orchestration.py -q`

Expected: structured, unstructured, hybrid, clarification and no-answer integration cases pass.

### Task 8: FastAPI 接口、统一异常和能力状态

**Files:**
- Create: `backend/app/api/dependencies.py`, `errors.py`, `schemas.py`
- Create: `backend/app/api/routes/health.py`, `ingestions.py`, `documents.py`, `entities.py`, `queries.py`, `evaluations.py`
- Create: `backend/app/main.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Produces: `create_app() -> FastAPI`; documented `/api/v1/health`, `/capabilities`, `/ingestions`, `/documents`, `/entities`, `/metrics`, `/query`, `/query/structured`, `/query/rag`, `/evaluations` endpoints.

- [x] **Step 1: Write failing API contract tests**

```python
def test_query_endpoint_returns_traceable_contract(client):
    response = client.post("/api/v1/query", json={"question": "哪个部门合同金额最高？"})
    assert response.status_code == 200
    body = response.json()
    assert body["query_mode"] == "STRUCTURED"
    assert body["trace_id"] == response.headers["x-trace-id"]

def test_invalid_upload_has_uniform_error(client):
    response = client.post("/api/v1/ingestions", files={"file": ("x.exe", b"x")})
    assert response.status_code == 415
    assert set(response.json()["error"]) == {"code", "message", "details", "trace_id"}
```

- [x] **Step 2: Verify RED**

Run: `python -m pytest backend/tests/test_api.py -q`

Expected: missing app factory.

- [x] **Step 3: Implement dependency wiring, middleware, routes and OpenAPI models**

Create application-scoped services, per-request DB sessions, trace propagation, structured logs, validation handlers and safe status codes. Never return stack traces, provider secrets or raw absolute upload paths.

- [x] **Step 4: Verify GREEN and OpenAPI endpoint coverage**

Run: `python -m pytest backend/tests/test_api.py -q`

Expected: endpoint success/error/upload/status/document/entity/metric/query/evaluation tests pass.

### Task 9: 固定黄金集、实际基线/优化实验与报告

**Files:**
- Create: `data/eval/golden_dataset.json`
- Create: `backend/app/evaluation/metrics.py`
- Create: `backend/app/evaluation/runner.py`
- Create: `backend/app/evaluation/report.py`
- Create: `scripts/run_eval.py`
- Generate: `artifacts/eval/baseline.json`, `optimized.json`, `comparison.md`
- Test: `backend/tests/test_evaluation.py`

**Interfaces:**
- Produces: `retrieval_metrics`, `answer_metrics`, `EvaluationRunner.run(strategy)`, `write_comparison`.

- [x] **Step 1: Write failing metric tests with hand-computed fixtures**

```python
def test_retrieval_metrics_match_hand_calculation():
    metrics = retrieval_metrics(["c2", "c1"], {"c1"}, k=2)
    assert metrics.mrr == pytest.approx(0.5)
    assert metrics.recall_at_k == 1.0
    assert metrics.precision_at_1 == 0.0
```

- [x] **Step 2: Verify RED, implement metrics, verify GREEN**

Run: `python -m pytest backend/tests/test_evaluation.py -q`

Expected first run: missing evaluation module; final run: MRR, Recall@K, Precision@1, evidence hit, false recall, answer/citation/refusal/SQL/router metrics pass.

- [x] **Step 3: Add ten-category golden cases and run baseline before optimization**

Run: `python scripts/run_eval.py --strategy bm25 --output artifacts/eval/baseline.json`

Expected: JSON contains dataset hash, seed, configuration, aggregate metrics and per-question results derived from the actual run.

- [x] **Step 4: Run the single-variable optimized experiment**

Hypothesis: enabling local hash-vector recall, RRF and deterministic reranking improves evidence recall without increasing no-answer false recall. Run: `python scripts/run_eval.py --strategy hybrid --output artifacts/eval/optimized.json --compare artifacts/eval/baseline.json`.

Expected: optimized JSON and Markdown comparison record metric deltas, adoption decision and side effects; retain only claims supported by these files.

### Task 10: React 三页演示与组件测试

**Files:**
- Create: `frontend/package.json`, `vite.config.ts`, `tsconfig*.json`, `eslint.config.js`, `index.html`
- Create: `frontend/src/main.tsx`, `App.tsx`, `styles.css`
- Create: `frontend/src/types/api.ts`, `services/api.ts`
- Create: `frontend/src/components/AnswerPanel.tsx`, `CitationList.tsx`, `StructuredResult.tsx`, `MetricCards.tsx`, `StatusBadge.tsx`
- Create: `frontend/src/pages/QueryPage.tsx`, `IngestionPage.tsx`, `EvaluationPage.tsx`
- Test: `frontend/src/**/*.test.tsx`, `frontend/src/test/setup.ts`

**Interfaces:**
- Consumes: FastAPI JSON contracts.
- Produces: accessible routes/tabs for 智能问数、数据接入、评估实验.

- [x] **Step 1: Write failing component tests before components**

```tsx
it('shows mode, confidence, SQL, structured rows and citations', () => {
  render(<AnswerPanel response={completeQueryResponse} />)
  expect(screen.getByText('HYBRID')).toBeInTheDocument()
  expect(screen.getByText(/95%/)).toBeInTheDocument()
  expect(screen.getByText(/SELECT/)).toBeInTheDocument()
  expect(screen.getByText('测试报告-v2.pdf')).toBeInTheDocument()
})
```

- [x] **Step 2: Install dependencies and verify RED**

Run: `npm --prefix frontend install` then `npm --prefix frontend test -- --run`.

Expected: tests fail because pages and components are missing.

- [x] **Step 3: Implement typed API client, shell and three responsive pages**

Question page renders presets, answer, mode, confidence, plan, SQL, table, citations, warnings and refusal; ingestion page uploads, polls status and previews normalized lineage; evaluation page runs/loads real artifacts, metrics, per-case results, failures and comparison.

- [x] **Step 4: Verify GREEN, type-check and production build**

Run: `npm --prefix frontend test -- --run`, `npm --prefix frontend run typecheck`, `npm --prefix frontend run build`.

Expected: component tests pass, TypeScript exits 0 and `frontend/dist` is created.

### Task 11: Docker、本地命令、文档与演示冒烟

**Files:**
- Create: `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`
- Create: `scripts/setup.ps1`, `seed.py`, `smoke_demo.py`, `check.py`, `run_local.ps1`
- Create: `README.md`
- Create: `docs/architecture.md`, `data-model.md`, `semantic-layer.md`, `ingestion-and-normalization.md`, `rag-and-retrieval.md`, `evaluation.md`, `security.md`, `api.md`, `demo.md`
- Modify: `Makefile`, `.env.example`
- Test: `backend/tests/test_demo_flow.py`

**Interfaces:**
- Produces: `make setup`, `make seed`, `make test`, `make eval`, `make run`, `make check`; PowerShell equivalents for Windows.

- [x] **Step 1: Write failing end-to-end demo flow test**

```python
def test_fresh_database_demo_flow(tmp_path):
    result = run_demo(database_path=tmp_path / "demo.db")
    assert result.seeded_suppliers == 10
    assert result.ingested_types == {"pdf", "docx", "xlsx", "csv", "md"}
    assert result.query_modes == {"STRUCTURED", "UNSTRUCTURED", "HYBRID", "NO_ANSWER"}
```

- [x] **Step 2: Verify RED, implement scripts and verify GREEN**

Run: `python -m pytest backend/tests/test_demo_flow.py -q`.

Expected first run: missing demo runner; final run: fresh-db seed, ingestion, indexing and four query modes pass.

- [x] **Step 3: Write complete documentation from actual contracts and artifacts**

Include Mermaid architecture/data-flow diagrams, entity relationships, metric formulas, safe compilation, parser degradation, retrieval scoring, evaluation configuration, API examples, preset demo script, synthetic-data disclaimer, fully offline capabilities, optional adapters and exact provenance of displayed metrics.

- [x] **Step 4: Validate deployment configuration**

Run: `docker compose config` and, if the daemon is available, `docker compose build` with a bounded timeout. Record any environment-only limitation with its exact command output; local execution remains authoritative.

### Task 12: 全量质量门禁与验收审计

**Files:**
- Modify only files implicated by failing checks.
- Generate: `artifacts/verification/summary.json` and `artifacts/verification/commands.md` from actual command results.

**Interfaces:**
- Consumes every earlier deliverable.
- Produces reproducible evidence for all final claims.

- [ ] **Step 1: Run format, lint and type gates**

Run: `python -m ruff format --check backend scripts`, `python -m ruff check backend scripts`, `python -m mypy backend/app scripts`, `npm --prefix frontend run lint`, `npm --prefix frontend run typecheck`.

Expected: every command exits 0; any defect gets a failing regression test before correction when it changes behavior.

- [ ] **Step 2: Run full tests and production build**

Run: `python -m pytest backend/tests -q`, `npm --prefix frontend test -- --run`, `npm --prefix frontend run build`.

Expected: zero failed tests and successful production bundle.

- [ ] **Step 3: Recreate data and rerun both evaluations from a clean local database**

Run: `python scripts/seed.py --reset`, baseline command, optimized command, and `python scripts/smoke_demo.py`.

Expected: five source formats ingest, all four terminal query outcomes are demonstrated, and artifacts contain fresh timestamps plus the same dataset hash.

- [ ] **Step 4: Audit safety and completeness**

Run repository scans for credential patterns, unsafe SQL execution, real-company/confidential markers, unresolved implementation markers, empty docs and untracked generated secrets. Compare every requirement in the design spec with code, tests, artifacts or documentation evidence.

- [ ] **Step 5: Record only fresh verified results**

Write command, exit code, duration, test counts, build status, evaluation metrics, baseline/optimized deltas, local fallbacks and optional external limitations to verification artifacts and the README. Final handoff cites those exact results and no estimated metric.
