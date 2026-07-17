# 演示手册

## 1. 环境与数据

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
.venv\Scripts\python.exe scripts/seed.py --reset
```

种子命令应输出 10 家供应商、16 份文档、47 个 chunk，以及 `csv/docx/md/pdf/txt/xlsx` 六种类型。所有名称与内容均为合成数据。

启动：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_local.ps1 -NoSeed
```

## 2. 智能问数页

依次点击或输入：

1. “哪个部门的合同总金额最高？”确认模式为 `STRUCTURED`，展开 Query Plan 与 SQL；结果应指向技术创新部和 `74000000`。
2. “星海数科第二版测试报告中的主要技术短板是什么？”确认模式为 `UNSTRUCTURED`，答案提到旧版数据库驱动、代理适配层和约 12%，引用能定位 PDF 页码/chunk。
3. “合同金额最高的供应商在测试报告中有哪些交付风险？”确认模式为 `HYBRID`：结构化结果先定位云岚智算 `32000000`，引用只来自该供应商材料。
4. “火星量子传送门专利编号是什么？”确认模式为 `NO_ANSWER`，没有伪造 SQL 或引用。

页面同时展示置信度、分阶段耗时、SQL 参数、结构化表格、检索评分明细、warnings 与 trace ID。

## 3. 数据接入页

拖入一份支持文件，填写供应商/产品别名、文档类型和版本。页面应展示逐文件成功/失败、预览和批次 ID；下方文档列表展示 canonical supplier/product、版本、解析质量与 chunk 数。再次上传相同内容/版本不会重复建文档；换版本会保留新版本。

可故意上传 `.exe` 或伪造签名文件验证明确错误；不要使用真实企业材料。

## 4. 评估实验页

分别运行 BM25 基线和混合检索。确认指标来自 API 返回的评估 JSON，查看 dataset hash、seed、处理栈、逐题 PASS/FAIL、答案和引用 chunk。当前固定产物应显示 Recall@K 从 0.7500 到 0.8333，误召回保持 0；页面据此给出“采用混合检索”。

## 5. 自动冒烟与质量门禁

```powershell
# 全新数据库四模式端到端
.venv\Scripts\python.exe scripts/smoke_demo.py --database artifacts/runtime/demo.db --upload-dir artifacts/runtime/uploads --reset

# 完整质量门禁
.venv\Scripts\python.exe scripts/check.py
```

冒烟脚本不是模拟响应：它创建 SQLite 表、种入业务实体、解析 16 份文件、构建检索器，然后调用与 API 相同的 `QueryOrchestrator`。任一问题的实际终态与预期不一致就以非零状态失败。

## 6. 重置与停止

本地脚本使用 Ctrl+C 同时清理 Vite 和 Uvicorn。Docker 使用：

```powershell
docker compose down
```

若要连持久卷一起清除合成运行数据，需明确执行 `docker compose down -v`；该命令会删除 Compose 命名卷中的数据库和运行评估产物。
