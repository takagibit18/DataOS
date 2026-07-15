# 评估设计与实测结果

## 黄金集

`data/eval/golden_dataset.json` 固定随机种子 `20260715`、`K=5`，覆盖 10 个不同类别：单文档、跨文档、供应商对比、统计、混合、别名、指标口径、时间过滤、无答案和错误前提。每条样例保存期望路由/终态、答案关键词、相关 chunk ID 和是否应拒答。

数据集 SHA-256：`a5576da1d22c6d78d651f43d2b5de78fda1f6fd6568131a1bc157063c9b56c06`。语料由种子脚本重新摄取 16 份文档、47 个 chunk，语料哈希为 `13d2adb303121c0a95f2c7234ea753de5e072d00a067f5cee1c315ff9026817d`。

## 指标定义

- `MRR = mean(1 / 首个相关证据排名)`。
- `Recall@K = Top K 相关证据数 / 全部相关证据数`。
- `Precision@1`：第一条是否相关。
- 核心证据命中率：有相关集的样例是否至少召回一条相关证据。
- 无答案误召回率：应拒答样例是否错误返回证据。
- 答案关键词召回：预声明关键词在答案中的覆盖率。
- 引用正确率：引用 chunk 中属于黄金相关集的比例；无引用且应拒答视为正确。
- 拒答、SQL 安全、Router、终态准确率均按逐题 0/1 计算。
- case 只有在路由、终态、拒答、SQL、关键词、引用和误召回条件全部满足时才通过。

## 单变量对照

两组实验保持数据、黄金集、K、阈值和生成器不变，只切换检索处理栈：

- 基线：BM25。
- 优化：BM25 + 哈希向量 + RRF + 确定性重排，作为一个候选排序策略变量。

| 指标 | 基线 | 优化 | 差值 |
|---|---:|---:|---:|
| MRR | 0.8333 | 0.8333 | +0.0000 |
| Recall@K | 0.7500 | 0.8333 | +0.0833 |
| Precision@1 | 0.7500 | 0.7500 | +0.0000 |
| 核心证据命中率 | 1.0000 | 1.0000 | +0.0000 |
| 无答案误召回率 | 0.0000 | 0.0000 | +0.0000 |
| 答案关键词召回 | 0.8500 | 0.9000 | +0.0500 |
| 引用正确率 | 0.9667 | 0.9667 | +0.0000 |
| 拒答 / SQL / Router / 模式准确率 | 1.0000 | 1.0000 | +0.0000 |
| 严格逐题通过率 | 0.8000 | 0.8000 | +0.0000 |

采用混合检索，因为 Recall@K 提升 0.0833 且无答案误召回没有上升。严格逐题通过率没有改善，因此产物明确保留跨文档/对比类失败细节，不能将采用结论解释为“所有问题已通过”。

## 可复现命令与产物

```powershell
.venv\Scripts\python.exe scripts/run_eval.py --strategy bm25 --output artifacts/eval/baseline.json
.venv\Scripts\python.exe scripts/run_eval.py --strategy hybrid --output artifacts/eval/optimized.json --compare artifacts/eval/baseline.json --report artifacts/eval/comparison.md
```

- `baseline.json` / `optimized.json`：配置、聚合指标、每题检索/答案指标、SQL、引用和通过状态。
- `comparison.md`：差值、采用规则与副作用。
- 评估页直接读取这些 JSON；显示数字不是前端常量。
