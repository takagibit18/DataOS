# DataOS 检索实验对比

- 黄金集哈希：`a5576da1d22c6d78d651f43d2b5de78fda1f6fd6568131a1bc157063c9b56c06`
- 固定随机种子：`20260715`
- 基线：`bm25`，处理栈 `['bm25']`
- 优化：`hybrid`，处理栈 `['bm25', 'hash-vector', 'rrf', 'deterministic-reranker']`

| 指标 | 基线 | 优化 | 差值 |
|---|---:|---:|---:|
| mrr | 0.8333 | 0.8333 | +0.0000 |
| recall_at_k | 0.7500 | 0.8333 | +0.0833 |
| precision_at_1 | 0.7500 | 0.7500 | +0.0000 |
| evidence_hit_rate | 1.0000 | 1.0000 | +0.0000 |
| false_recall_rate | 0.0000 | 0.0000 | +0.0000 |
| answer_keyword_recall | 0.8500 | 0.9000 | +0.0500 |
| citation_precision | 0.9667 | 0.9667 | +0.0000 |
| refusal_accuracy | 1.0000 | 1.0000 | +0.0000 |
| sql_safety | 1.0000 | 1.0000 | +0.0000 |
| router_accuracy | 1.0000 | 1.0000 | +0.0000 |
| mode_accuracy | 1.0000 | 1.0000 | +0.0000 |
| case_pass_rate | 0.8000 | 0.8000 | +0.0000 |

## 采用结论

**采用。** Recall@K 实测提升，且无答案误召回率未上升。

## 可观测副作用

- Precision@1 差值：+0.0000。
- 无答案误召回率差值：+0.0000。
- 本报告只陈述上述运行产物中的实测值，不外推线上效果。
