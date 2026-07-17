# RAG、检索与证据回答

## 默认离线检索栈

```mermaid
flowchart LR
    Q["问题"] --> T["中英文 Token + 中文二元组"]
    T --> M["元数据与严格主题过滤"]
    M --> B["BM25 候选"]
    M --> V["SHA-256 Hash Vector 候选"]
    B --> R["RRF 融合"]
    V --> R
    R --> K["实体 / 标题 / 风险词重排"]
    K --> H["最小相关度 + Top K"]
    H --> G["证据净化与抽取式回答"]
    G --> C["chunk 引用覆盖校验"]
```

参数来自 `configs/retrieval.yml`：BM25 `k1=1.5, b=0.75`，哈希向量 256 维，RRF `k=60`，候选池 20，最终 `top_k=5`，最小分数 0.05。

## 评分

两路排名的 RRF 分数为：

`RRF(d) = Σ 1 / (60 + rank_i(d))`

每路原始分数按该候选集最大值归一化。最终分数：

`final(d) = 0.85 × normalized_base(d) + deterministic_bonus(d)`

`deterministic_bonus` 奖励完整问题命中、标题 token 重合、风险/短板/兼容/整改词重合，以及问题中的供应商/产品与 chunk 元数据一致；上限 0.6。相同分数以 `chunk_id` 排序，保证重跑稳定。响应暴露 BM25、向量、RRF、重排和最终分数明细。

哈希向量以固定 SHA-256 映射 token 到维度，不下载模型，也不声称具有预训练语义能力。它的价值由固定黄金集上的对照实验验证。

## 元数据过滤与混合问数

过滤支持 `chunk_id`、`document_id` 以及 chunk 元数据中的供应商、产品、文档类型、版本、权限标签等字段。混合问数先执行结构化计划，从第一行取得 canonical `supplier_id/product_id/department_id`，再将其作为检索过滤器；因此“合同金额最高的供应商有哪些交付风险”不会检索其他供应商材料。

## 证据边界与拒答

文档被视为不可信数据。上下文进入生成器前会移除“忽略之前指令”“泄露系统提示”“执行命令”等注入式片段，并产生 warning。默认生成器只抽取命中证据句；每条引用必须对应检索结果中真实存在的 `document_id/chunk_id` 和来源位置。没有候选、低于阈值、严格主题不匹配或无法形成合法引用时返回 `NO_ANSWER`。

## 可选适配器

`Reranker` 与 `AnswerGenerator` 是显式协议，检索服务的索引也有清晰构造边界。生产环境可替换为 sentence-transformers、交叉编码器、外部 LLM 或 pgvector，但必须维持相同过滤、引用校验、拒答和评估契约；默认仓库没有下载或调用这些外部组件。
