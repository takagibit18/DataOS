# 企业多源数据语义治理与智能问数系统设计规格

## 1. 目标与边界

本项目实现一个由合成供应商数据驱动、完全可离线运行的企业数据语义治理与智能问数系统。系统统一接入结构化业务数据与 PDF、DOCX、XLSX、CSV、TXT/Markdown 文档，完成抽取、归一化、结构化存储、检索索引、问题路由、安全查询、证据回答和确定性评估。

系统不是 ERP、湖仓、通用 Agent 或单次 LLM API 包装。核心演示不依赖付费 API、PostgreSQL、对象存储或外部模型。外部 LLM、Embedding、Reranker 与 pgvector 仅通过适配器作为可选增强，不影响本地闭环。

所有业务名称、文档与指标均为虚构合成内容，不使用任何真实机构标识、内部系统截图或保密数据。

## 2. 技术路线选择

采用前后端分离的模块化单体单仓库：

- 后端使用 Python 3.11+、FastAPI、Pydantic v2、SQLAlchemy 和 SQLite。
- 前端使用 React、TypeScript、Vite、Vitest 与 Testing Library。
- 默认检索使用本地 BM25 与哈希词项向量余弦检索，RRF 融合并通过确定性重排器增强实体和字段命中。
- 默认回答生成使用可追溯的抽取式模板，只总结实际 SQL 结果和检索证据。
- 生产适配点通过 Protocol/抽象基类提供，不把外部依赖混入领域逻辑。

未采用的路线：

1. FastAPI 同进程内嵌全部 UI。启动简单，但前端测试、类型边界和作品展示质量较弱。
2. 摄取、检索、问数拆分微服务。部署形态更接近大型平台，但对离线演示而言运维成本过高，且会削弱可重复测试性。

模块化单体保留清晰边界，同时可在未来将适配器独立部署，不牺牲当前的本地可运行性。

## 3. 仓库结构与模块职责

```text
backend/
  app/
    api/               # 路由、请求/响应模型、统一异常
    core/              # 配置、日志、追踪、数据库生命周期
    domain/            # ORM 实体、枚举、跨模块数据契约
    ingestion/         # 文件校验、解析器、批次与幂等流水线
    normalization/     # 配置化别名、指标、枚举、单位与冲突处理
    storage/           # Repository、种子数据与索引持久化
    semantic_layer/    # 指标与维度目录、口径定义
    structured_query/  # 本地语义解析、Query Plan、验证、SQL 编译执行
    retrieval/         # BM25、向量、RRF、过滤与重排
    generation/        # 确定性回答、引用校验、可选 LLM Provider
    orchestration/     # Query Router 与 STRUCTURED/RAG/HYBRID 编排
    evaluation/        # 黄金集、指标、实验运行和报告
    security/          # 文件名、SQL 与 Prompt Injection 防护
  tests/
frontend/
  src/
    pages/             # 智能问数、数据接入、评估
    components/        # 结果表、引用、状态、指标卡等可测试组件
    services/          # 类型化 API 客户端
    types/             # 与 OpenAPI 响应一致的前端类型
data/
  raw/                 # 生成的多格式合成材料
  samples/             # 结构化合成业务数据
  eval/                # 固定黄金集
configs/               # 归一化规则、语义层和检索配置
scripts/               # 环境、种子、评估、演示与质量门禁
artifacts/eval/        # 实际运行生成的基线、优化与对比结果
docs/                  # 架构、数据模型、语义层、安全、API 与演示文档
```

每个模块只暴露契约和服务对象；API 路由不直接解析文件、拼 SQL 或实现检索算法。

## 4. 领域模型与血缘

核心表包括 Supplier、ProductService、Evaluation、ProcurementProject、Contract、Payment、Department、Document、DocumentChunk、MetricDefinition、EntityAlias、DataSource、IngestionJob、IngestionFile、NormalizedValue 和 ConflictRecord。

主要关系：

- Supplier 通过 SupplierProduct 提供 ProductService，并通过 ProjectSupplier 参与 ProcurementProject。
- ProcurementProject 关联 Contract；Contract 关联 Supplier、Department 并产生 Payment。
- Evaluation 关联 Supplier，可选关联 ProductService，并保留评价日期和多维分数。
- Document 关联 DataSource、Supplier 与 ProductService；DocumentChunk 保存页码/工作表/章节、权限域、校验值和解析质量。
- EntityAlias 将来源写法映射到 canonical entity；NormalizedValue 与 ConflictRecord 保留原值、标准值、来源优先级、采用值及理由。

所有摄取数据通过 `ingestion_id -> data_source -> document -> chunk` 形成可查询血缘。原始文件 SHA-256 与来源版本共同确定幂等键；同一内容重复上传返回已有结果，不重复建索引。

## 5. 摄取与归一化数据流

```text
上传/批量种子
  -> 扩展名、MIME、大小和安全文件名校验
  -> PDF/DOCX/XLSX/CSV/TXT 解析器适配器
  -> 统一 ExtractedDocument/ExtractedChunk 模型
  -> SHA-256 去重与版本识别
  -> 别名、指标、枚举、金额、比例、日期归一化
  -> 冲突决议与采用原因记录
  -> SQLite 事务写入
  -> BM25/向量索引刷新
```

批次按文件隔离错误；一个文件失败不会回滚其他文件。PDF 表格提取失败时保留页面文本并将解析质量标记为 `DEGRADED`，错误详情进入摄取任务状态。解析结果可通过文档和 chunk API 预览。

归一化规则来自 YAML 配置。精确别名优先，其次采用大小写、空白和标点统一后的标准写法；未命中的实体保留原值并标记待确认。冲突决议按来源优先级、更新时间、完整度顺序确定，所有候选均保留。

## 6. 安全结构化问数

结构化链路为：

```text
问题 -> 本地语义解析 -> SemanticQueryPlan -> 规则验证
     -> 参数化 SELECT 编译 -> 只读连接执行 -> 结果解释
```

`SemanticQueryPlan` 包含 metric、aggregation、dimensions、filters、time_range、order_by、limit。语义目录配置合同金额、付款金额、供应商数、综合评分、技术评分与交付评分，支持 COUNT/SUM/AVG/MIN/MAX、Top K、时间过滤以及供应商、产品类别和部门维度。

编译器只从受控语义目录选择表、JOIN、字段和聚合表达式；用户文本永不作为 SQL 标识符。所有值均绑定参数。验证器拒绝未知指标/维度、非法聚合、超限行数和不支持的组合。最终 SQL 经过单语句 SELECT 审计，禁止注释、DDL、DML、PRAGMA、ATTACH 和危险函数，并在只读 SQLite 连接上执行。

响应保留 Query Plan、脱敏后的 SQL、参数、执行耗时和结果摘要。无法唯一解析指标或实体时返回 CLARIFICATION，不猜测执行。

## 7. RAG 与证据回答

默认离线检索流程：

```text
问题规范化/同义词扩展
  -> 元数据过滤
  -> BM25 候选 + 本地哈希词项向量候选
  -> RRF 融合
  -> 实体/标题/风险词确定性重排
  -> 相关性阈值过滤
  -> 上下文构造
  -> 抽取式回答
  -> chunk_id 引用覆盖校验
```

哈希词项向量使用固定维度与固定种子，将中文词/字符 n-gram 和英文 token 映射为稀疏向量；无需下载模型且结果可重复。EmbeddingProvider、RerankerProvider 与 AnswerGenerator 接口允许替换为 sentence-transformers、外部服务或 pgvector。

文档内容始终作为不可信证据，不作为系统指令。上下文构造会标识来源边界并过滤典型 Prompt Injection 片段。默认生成器仅抽取命中句并附 chunk_id；引用校验会删除无来源结论。低于阈值、实体不匹配或引用不足时返回 NO_ANSWER。

## 8. 统一编排

Query Router 使用语义指标词、统计意图、文档证据词、风险/优势词和实体线索，将问题分类为 STRUCTURED、UNSTRUCTURED、HYBRID、CLARIFICATION 或 NO_ANSWER。

- STRUCTURED：运行安全 Query Plan 与 SQL。
- UNSTRUCTURED：运行带过滤的混合检索和证据回答。
- HYBRID：先运行结构化查询，从结果提取供应商/产品/合同实体，再限定元数据进行文档检索，最终融合数值结论与文档证据。
- CLARIFICATION：关键指标、实体或时间范围存在不可消除歧义。
- NO_ANSWER：没有足够结构化结果或检索证据。

统一响应包含 answer、query_mode、confidence、structured_result、semantic_query_plan、generated_sql、citations、retrieved_chunks、warnings、no_answer_reason、trace_id 和分阶段 latency。

## 9. API 与前端

后端提供：

- `GET /api/v1/health` 与 `GET /api/v1/capabilities`
- `POST /api/v1/ingestions`、`POST /api/v1/ingestions/batch`、`GET /api/v1/ingestions/{id}`
- `GET /api/v1/documents`、`GET /api/v1/documents/{id}/chunks`
- `GET /api/v1/entities`、`GET /api/v1/metrics`
- `POST /api/v1/query`、`POST /api/v1/query/structured`、`POST /api/v1/query/rag`
- `POST /api/v1/evaluations`、`GET /api/v1/evaluations`、`GET /api/v1/evaluations/{id}`

所有错误响应使用 `code/message/details/trace_id`，中间件为每次请求生成或透传 trace_id。上传、输入长度、枚举和分页均由 Pydantic 校验。

前端包含统一侧栏与三页：

1. 智能问数：预设问题、答案、模式、置信度、Query Plan、安全 SQL、结果表、引用和警告。
2. 数据接入：拖放上传、任务状态、错误、抽取预览、规范实体、版本和来源。
3. 评估实验：运行评估、指标卡、逐题结果、失败样例、基线/优化差异。

页面默认连接本地 API；加载、空、失败和无答案状态均有明确反馈。界面强调证据链与评估可解释性，不加入无关动画。

## 10. 合成数据与评估实验

确定性种子脚本生成 10 家虚构供应商、4 类产品/服务、4 个部门、采购项目、合同、付款与多维评测，并生成 PDF、DOCX、XLSX、CSV、TXT/Markdown 材料。数据包含中英文别名、金额单位差异、日期格式差异、版本冲突、缺失字段、兼容性风险、安全能力和交付风险。

固定黄金集覆盖单文档、跨文档、供应商对比、统计、混合、别名、口径、时间过滤、无答案与错误前提。每条样例声明期望路由、答案关键词/数值、相关 chunk_id 和是否应拒答。

基线实验使用 BM25 单路召回；优化实验只改变一个主要变量：启用 BM25 + 本地向量的 RRF 融合及确定性重排。两次运行固定数据、黄金集、随机种子、K 值和阈值，输出：

- `artifacts/eval/baseline.json`
- `artifacts/eval/optimized.json`
- `artifacts/eval/comparison.md`

实际计算 MRR、Recall@K、Precision@1、核心证据命中率、无答案误召回率、答案正确性、引用正确率/覆盖率、拒答准确率、SQL 成功率与 Router 准确率。文档和 README 只引用真实运行结果。

## 11. 错误、安全与降级

- 文件：扩展名/MIME/大小白名单，安全文件名，隔离目录，防路径穿越，内容校验和，解析失败显式标记。
- SQL：语义白名单编译、绑定参数、SELECT 单语句审计、只读连接、超时进度处理器、最大行数。
- 文档：证据/指令隔离、注入模式标记、引用校验、低置信度拒答。
- API：统一异常、trace_id、结构化日志，不回传堆栈或密钥。
- 外部依赖：默认 LOCAL；配置存在时启用 LLM_ENABLED；PostgreSQL/pgvector 仅在 PRODUCTION 适配器中启用。任何外部失败都回退到确定性本地实现并产生 warning。

## 12. 测试与质量门禁

后端单元和集成测试覆盖所有解析器、归一化、幂等、冲突、Query Plan、安全 SQL、BM25、向量、混合、重排、拒答、路由、混合问数、API 和评估指标。前端组件测试覆盖问数关键字段、引用、无答案、上传状态和评估结果。

统一脚本/Makefile 提供 setup、seed、test、eval、run、lint 和 check。最终质量门禁依次执行：

1. Ruff 格式与 lint。
2. Python 类型检查。
3. pytest。
4. 前端 lint、类型检查、Vitest 与生产构建。
5. Docker Compose 配置校验或在 Docker 不可用时记录原因。
6. 空数据库种子与多格式摄取。
7. 基线与优化评估。
8. API/前端端到端演示冒烟测试。
9. 密钥、真实数据、占位符和未解释 TODO 扫描。

## 13. 验收标准

交付只有在以下事实均由实际命令验证后完成：离线种子成功；五类文档可摄取且有血缘；别名/字段/单位/冲突可归一化；结构化、非结构化、混合与无答案问题均有正确模式；SQL 受控；回答有引用；三页 UI 可构建并展示真实 API 数据；黄金集、两次评估和对比报告存在；后端和前端测试通过；Docker 或本地运行方式有验证记录；所有要求文档完整；仓库无真实密钥、真实机构数据、核心 TODO 或伪造指标。
