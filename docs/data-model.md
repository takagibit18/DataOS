# 数据模型与血缘

## 领域关系

```mermaid
erDiagram
    SUPPLIER }o--o{ PRODUCT_SERVICE : provides
    SUPPLIER }o--o{ PROCUREMENT_PROJECT : participates
    DEPARTMENT ||--o{ PROCUREMENT_PROJECT : owns
    PROCUREMENT_PROJECT ||--o{ CONTRACT : contains
    SUPPLIER ||--o{ CONTRACT : signs
    DEPARTMENT ||--o{ CONTRACT : budgets
    CONTRACT ||--o{ PAYMENT : produces
    SUPPLIER ||--o{ EVALUATION : receives
    PRODUCT_SERVICE o|--o{ EVALUATION : evaluates
    DATA_SOURCE ||--o{ CONTRACT : supplies
    DATA_SOURCE ||--o{ EVALUATION : supplies
    DATA_SOURCE ||--o{ DOCUMENT : supplies
    SUPPLIER o|--o{ DOCUMENT : describes
    PRODUCT_SERVICE o|--o{ DOCUMENT : describes
    DOCUMENT ||--o{ DOCUMENT_CHUNK : contains
    INGESTION_JOB ||--o{ INGESTION_FILE : tracks
    DOCUMENT o|--o{ INGESTION_FILE : creates
    ENTITY_ALIAS }o--|| SUPPLIER : resolves
```

`EntityAlias` 的 `canonical_entity_id` 也可指向 `ProductService`；图中以供应商关系代表同一种解析机制。

## 核心表

| 表 | 关键字段 | 作用 |
|---|---|---|
| `suppliers` | `id`, `canonical_name`, `credit_rating` | 供应商主数据 |
| `product_services` | `id`, `canonical_name`, `category` | 产品/服务目录 |
| `departments` | `id`, `code`, `name` | 组织维度 |
| `procurement_projects` | `project_code`, `department_id`, `budget_amount` | 采购项目 |
| `contracts` | `supplier_id`, `department_id`, `amount`, `signed_date`, `version` | 合同事实 |
| `payments` | `contract_id`, `amount`, `payment_date`, `status` | 付款事实 |
| `evaluations` | 三类评分、供应商/产品/部门、日期、来源版本 | 评测事实 |
| `documents` | SHA-256、版本、规范实体、解析质量、`ingestion_id` | 文档级血缘 |
| `document_chunks` | `chunk_id`、位置、文本、权限标签、质量、元数据 | 检索与引用最小单元 |
| `ingestion_jobs/files` | 批次状态、逐文件状态、错误、预览 | 摄取可观测性 |
| `metric_definitions` | 业务定义、公式、允许聚合/维度、口径说明 | 可展示指标目录 |
| `entity_aliases` | 原别名、归一键、canonical ID、优先级 | 实体解析 |
| `normalized_values` / `conflict_records` | 原值、标准值、候选、采用值与理由 | 值级治理审计 |

## 稳定标识与幂等

- 业务主数据使用可读且稳定的 ID，如 `supplier-stellar`。
- 原文件保存 SHA-256；`documents` 对 `(checksum, version)` 建唯一约束。
- 相同内容与相同版本再次摄取返回既有 `document_id`，不会重复创建 chunk。
- 相同内容但新版本会保留为独立 `Document`。
- chunk ID 由文档校验值、版本、来源位置和文本校验值共同派生，因此同一语料可重复评估。

## 血缘路径

一次上传可由 `IngestionJob.id` 追到逐文件结果，再到 `Document.ingestion_id`、`Document.data_source_id` 和所有 `DocumentChunk`。每个 chunk 保留：页码、工作表名、章节路径、来源位置、供应商/产品 canonical ID、访问标签、checksum 与解析质量。引用响应只暴露已经存在的 chunk 和上述来源位置。

## 确定性种子规模

`scripts/seed.py --reset` 的固定结果为：10 家供应商、8 个产品/服务（4 类）、4 个部门、6 个项目、10 份合同（合计 151,000,000 CNY）、20 笔付款（合计 120,800,000 CNY）、20 条评测、16 份文档和 47 个 chunk。
