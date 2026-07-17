# 系统架构

## 架构目标

系统采用前后端分离的模块化单体。核心约束是：完全离线可运行、所有结论可追溯、结构化查询不能由用户文本直接拼 SQL、无证据时拒答、同一输入可重复评估。

```mermaid
flowchart LR
    U["使用者"] --> W["React 治理工作台"]
    W --> A["FastAPI /api/v1"]
    A --> I["摄取与归一化"]
    A --> O["Query Orchestrator"]
    A --> E["Evaluation Runner"]
    I --> P["PDF / DOCX / XLSX / CSV / Text 解析器"]
    I --> S["SQLite 领域与血缘存储"]
    O --> R["透明 Query Router"]
    R --> Q["Semantic Plan + 安全 SQL"]
    R --> G["BM25 + Hash Vector + RRF + Rerank"]
    Q --> S
    G --> S
    G --> X["抽取式回答 + 引用校验"]
    E --> O
    E --> F["JSON 与 Markdown 评估产物"]
```

## 模块边界

| 模块 | 责任 | 不负责 |
|---|---|---|
| `api` | HTTP 契约、依赖注入、统一错误、trace ID | 业务算法 |
| `ingestion` | 解析器注册、批次隔离、幂等写入 | SQL 问数 |
| `normalization` | YAML 规则、canonical ID、单位/日期转换、冲突选择 | 文档检索 |
| `semantic_layer` | 指标、维度、来源和允许 JOIN 的目录 | 执行任意 SQL |
| `structured_query` | 本地解析、计划验证、编译、只读执行 | LLM 直出 SQL |
| `retrieval` | BM25、哈希向量、过滤、融合、重排 | 无证据生成 |
| `generation` | 证据净化、抽取答案、引用覆盖 | 将文档当指令执行 |
| `orchestration` | 路由和结构化/RAG/混合编排 | 持久化实现 |
| `evaluation` | 黄金集、指标、两组实验、报告 | 使用估计指标 |

## 查询时序

```mermaid
sequenceDiagram
    participant UI as React UI
    participant API as FastAPI
    participant Router as Query Router
    participant SQL as Semantic SQL
    participant RAG as Retriever
    participant DB as SQLite

    UI->>API: POST /query {question}
    API->>Router: route(question)
    alt STRUCTURED
        Router->>SQL: parse + validate + compile
        SQL->>DB: parameterized SELECT
        DB-->>SQL: bounded rows
        SQL-->>API: plan + SQL + result
    else UNSTRUCTURED
        Router->>RAG: search(question)
        RAG->>DB: load governed chunks
        RAG-->>API: evidence + citations
    else HYBRID
        Router->>SQL: find ranked business entity
        SQL->>DB: read-only SELECT
        SQL-->>RAG: canonical supplier/product filter
        RAG->>DB: retrieve only matching chunks
        RAG-->>API: numeric result + evidence
    else CLARIFICATION / NO_ANSWER
        Router-->>API: reason without invented result
    end
    API-->>UI: unified response + trace_id + latency
```

## 运行拓扑

本地开发由 Vite `5173` 代理 `/api` 到 Uvicorn `8000`。Compose 中 Nginx `8080` 提供静态前端并将 `/api/` 反向代理到后端；后端使用 `/app/runtime` 命名卷中的 SQLite，语料和配置随只读镜像发布。默认不产生外部网络调用。

## 可观测性与确定性

- HTTP 中间件生成或透传格式合法的 `x-trace-id`；响应和统一错误均带追踪标识。
- 问数响应包含阶段级耗时：路由、语义解析、编译、执行、检索和生成。
- 文档使用 SHA-256、版本和稳定 chunk ID；评估固定语料、K、阈值、黄金集哈希和随机种子。
- 配置文件 `normalization.yml`、`semantic_layer.yml`、`retrieval.yml` 是行为版本的显式输入。
