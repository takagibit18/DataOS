# DataOS：企业多源数据语义治理与智能问数

DataOS 是一个可完全离线运行的企业级演示系统：它将结构化采购数据与 PDF、DOCX、XLSX、CSV、TXT/Markdown 材料统一接入，经过安全校验、语义归一化和可追溯索引后，用同一接口完成结构化问数、文档证据问答、混合问数与可靠拒答。

仓库中的公司、人员、合同、文档和指标均为确定性生成的虚构合成数据，不对应任何真实机构或内部系统，不代表任何机构的官方系统，也未使用内部或保密数据。默认 `LOCAL` 模式不需要 API Key、网络模型、PostgreSQL 或付费服务。

## 能力概览

- 10 家合成供应商、8 个产品/服务、4 个部门、10 份合同、20 笔付款与 20 条评测。
- 16 份合成材料，覆盖 PDF、DOCX、XLSX、CSV、TXT 和 Markdown；初始化后形成 47 个可引用 chunk。
- YAML 驱动的实体别名、指标口径、枚举、金额、比例与日期归一化。
- 受控 `SemanticQueryPlan`、白名单 JOIN、参数化只读 SQL、最大行数与超时保护。
- 本地 BM25、SHA-256 哈希向量、RRF 和确定性重排；回答逐条绑定文档、页码/工作表/章节与 `chunk_id`。
- React 三页工作台：智能问数、数据接入、评估实验。
- 固定黄金集、基线/优化对照、逐题明细和可复现质量门禁。

## 快速开始（Windows）

需要 Python 3.11+、Node.js 20+ 和 npm。首次安装：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

一键初始化并同时启动 API 与前端：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_local.ps1
```

打开：

- Web 工作台：`http://127.0.0.1:5173`
- OpenAPI：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/api/v1/health`

停止脚本会同时停止两个本地进程。初始化是幂等的；若要重建数据库：

```powershell
.venv\Scripts\python.exe scripts/seed.py --reset
```

## Docker Compose

```powershell
docker compose up --build
```

Web 位于 `http://127.0.0.1:8080`，API 同时暴露于 `http://127.0.0.1:8000`。后端以非 root 用户运行；SQLite 运行数据和评估产物位于命名卷。首次启动会自动执行幂等种子摄取。

## 四类预设问题

| 问题 | 预期模式 | 可验证输出 |
|---|---|---|
| 哪个部门的合同总金额最高？ | `STRUCTURED` | Query Plan、参数化 SQL、结果表 |
| 星海数科第二版测试报告中的主要技术短板是什么？ | `UNSTRUCTURED` | 抽取式答案与 chunk 引用 |
| 合同金额最高的供应商在测试报告中有哪些交付风险？ | `HYBRID` | 结构化实体先筛选，再检索对应供应商材料 |
| 火星量子传送门专利编号是什么？ | `NO_ANSWER` | 明确拒答，不制造引用 |

命令行可一次验证全部链路：

```powershell
.venv\Scripts\python.exe scripts/smoke_demo.py --reset
```

## 实测检索实验

固定黄金集哈希为 `a5576da1d22c6d78d651f43d2b5de78fda1f6fd6568131a1bc157063c9b56c06`，随机种子为 `20260715`，语料为 16 份文档 / 47 个 chunk，`K=5`。当前提交产物记录：

| 指标 | BM25 基线 | 混合检索 | 差值 |
|---|---:|---:|---:|
| Recall@K | 0.7500 | 0.8333 | +0.0833 |
| MRR | 0.8333 | 0.8333 | +0.0000 |
| Precision@1 | 0.7500 | 0.7500 | +0.0000 |
| 无答案误召回率 | 0.0000 | 0.0000 | +0.0000 |
| 答案关键词召回 | 0.8500 | 0.9000 | +0.0500 |
| 答案正确率 | 0.8000 | 0.9000 | +0.1000 |
| 引用覆盖率 | 0.9000 | 0.9333 | +0.0333 |
| 结构化执行成功率 | 1.0000 | 1.0000 | +0.0000 |

因此采用 BM25 + 哈希向量 + RRF + 确定性重排。这个结论只适用于仓库内固定语料与黄金集；逐题失败样例仍完整保留，不外推为生产效果。每份 JSON 的 `generated_at` 字段保存实际运行的 UTC 时间。来源：[baseline.json](artifacts/eval/baseline.json)、[optimized.json](artifacts/eval/optimized.json)、[comparison.md](artifacts/eval/comparison.md)。

## 最终质量证据

最后一次完整验收通过 141 个后端测试和 6 个前端测试；Ruff 格式/Lint、Mypy、ESLint、TypeScript、Vite 生产构建、全新数据库种子、四模式冒烟、Compose 配置和全仓安全扫描均通过。真实浏览器验证覆盖桌面/390px、混合答案、拒答、文件上传与评估页。Docker Desktop Linux engine 未运行，因此按有界探测规则只完成 Compose 配置校验，没有声称镜像构建成功。

机器可读摘要与逐命令退出码/耗时见 [summary.json](artifacts/verification/summary.json) 和 [commands.md](artifacts/verification/commands.md)。

## 常用命令

```powershell
# 后端与前端测试
make test

# 重跑两组确定性评估
make eval

# 格式、Lint、类型、测试、构建和评估
make check

# 不依赖 make 的同等质量门禁
.venv\Scripts\python.exe scripts/check.py

# 包含种子、冒烟、Docker 探测、安全审计和证据产物的最终验收
make verify
.venv\Scripts\python.exe scripts/verify.py
```

## 文档索引

- [系统架构](docs/architecture.md)
- [数据模型](docs/data-model.md)
- [语义层与安全 SQL](docs/semantic-layer.md)
- [摄取与归一化](docs/ingestion-and-normalization.md)
- [RAG 与检索](docs/rag-and-retrieval.md)
- [评估方法与实测结果](docs/evaluation.md)
- [安全模型](docs/security.md)
- [API 契约与示例](docs/api.md)
- [演示手册](docs/demo.md)

## 可选扩展边界

本地闭环是权威实现。`AnswerGenerator`、`Reranker` 等协议和模块边界允许接入外部 LLM、sentence-transformers、专业重排模型、PostgreSQL/pgvector 或对象存储；这些能力没有被伪装成已启用功能。密钥只能通过 `DATAOS_*` 环境变量注入，`.env` 与运行数据库均被 Git 忽略。
