# API 契约

默认地址 `http://127.0.0.1:8000/api/v1`，完整机器可读契约位于 `/openapi.json` 和 `/docs`。所有 JSON 使用 UTF-8；成功响应带 `x-trace-id`。

## 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 数据库连通性与运行模式 |
| GET | `/capabilities` | 文件类型、问数模式、检索策略、Provider 与限额 |
| POST | `/ingestions` | `multipart/form-data` 多文件批次摄取 |
| GET | `/ingestions` | 批次列表 |
| GET | `/ingestions/{ingestion_id}` | 批次与逐文件状态，可轮询 |
| GET | `/documents` | 文档列表，可按 `supplier_id/product_id` 过滤 |
| GET | `/documents/{document_id}/chunks` | 文档分块与来源位置 |
| GET | `/entities?entity_type=supplier` | 供应商/产品/部门及别名 |
| GET | `/metrics` | 指标定义与口径 |
| POST | `/query` | 自动路由统一问数 |
| POST | `/query/structured` | 强制结构化链路 |
| POST | `/query/rag` | 指定 BM25/vector/hybrid、Top K 和过滤器 |
| POST | `/evaluations` | 运行 `bm25` 或 `hybrid` 固定实验 |
| GET | `/evaluations` | 读取已生成完整评估产物 |

## 统一问数

```powershell
$body = @{ question = "合同金额最高的供应商在测试报告中有哪些交付风险？" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/query `
  -ContentType application/json -Body $body
```

响应关键字段：

```json
{
  "answer": "结构化结果：…… 文档证据：……",
  "query_mode": "HYBRID",
  "confidence": 0.95,
  "structured_result": {"columns": [], "rows": [], "execution_ms": 0.0},
  "semantic_query_plan": {"metric": "contract_amount", "aggregation": "SUM"},
  "generated_sql": "SELECT ... LIMIT :limit",
  "sql_parameters": {"limit": 1},
  "citations": [
    {
      "chunk_id": "chunk-...",
      "document_id": "document-...",
      "file_name": "cloudridge-nimbus-test-report-v1.pdf",
      "source_location": "page:2",
      "quote": "……"
    }
  ],
  "retrieved_chunks": [],
  "warnings": [],
  "no_answer_reason": null,
  "trace_id": "...",
  "latency": {"total_ms": 0.0, "stages": {}}
}
```

`query_mode` 可能为 `STRUCTURED`、`UNSTRUCTURED`、`HYBRID`、`CLARIFICATION`、`NO_ANSWER`。拒答时 `citations=[]`，并提供 `no_answer_reason`。

## RAG 过滤

```json
POST /api/v1/query/rag
{
  "question": "主要兼容性风险是什么？",
  "strategy": "hybrid",
  "top_k": 5,
  "filters": {
    "supplier_id": "supplier-stellar",
    "document_type": "TEST_REPORT",
    "access_tags": "public-demo"
  }
}
```

## 多文件摄取

表单字段 `file` 可重复；公共元数据字段包括 `supplier_name`、`product_name`、`document_type`、`document_version`、`data_time`、逗号分隔的 `access_tags` 和 `business_domain`。返回 `201` 和终态批次；客户端仍可使用返回的 `ingestion_id` 查询状态。

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/ingestions `
  -F "file=@data/raw/stellar-atlas-test-report-v2.pdf" `
  -F "supplier_name=Stellar Data" `
  -F "product_name=Atlas Governance" `
  -F "document_type=TEST_REPORT" `
  -F "document_version=2.0" `
  -F "access_tags=procurement,public-demo"
```

输入验证失败使用 4xx；业务错误统一为 `error.code/message/details/trace_id`。上传大小、查询长度、策略、Top K 和评估策略均在 API 边界验证。
