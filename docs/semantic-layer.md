# 语义层与安全结构化问数

## 配置目录

`configs/semantic_layer.yml` 是唯一允许的结构化查询目录。指标声明来源、表达式、默认/允许聚合和可用维度；维度声明每个来源下的固定 JOIN、输出列与 `GROUP BY`。用户文本不会成为表名、列名或 SQL 片段。

| 指标 ID | 业务口径 | 默认公式 | 维度 |
|---|---|---|---|
| `contract_amount` | 生效合同人民币金额 | `SUM(c.amount)` | 供应商、部门 |
| `payment_amount` | `PAID` 付款金额 | `SUM(p.amount)` | 供应商、部门 |
| `supplier_count` | 产品类别下去重供应商 | `COUNT(DISTINCT sp.supplier_id)` | 产品类别 |
| `overall_score` | 筛选期内评测记录等权平均 | `AVG(e.overall_score)` | 供应商、产品类别、部门 |
| `technical_score` | 技术维度等权平均，满分 100 | `AVG(e.technical_score)` | 同上 |
| `delivery_score` | 交付维度等权平均，满分 100 | `AVG(e.delivery_score)` | 同上 |

## 受控计划

本地语义解析器将问题映射为：

```json
{
  "metric": "contract_amount",
  "aggregation": "SUM",
  "dimensions": ["department"],
  "filters": [],
  "time_range": null,
  "order_by": {"field": "contract_amount", "direction": "DESC"},
  "limit": 1,
  "rationale": ["识别到合同金额", "识别到部门排名"]
}
```

计划验证器拒绝未知指标/维度、指标未授权的聚合、无对应时间字段的时间过滤、非法过滤字段和超过配置上限的行数。歧义无法消除时返回 `CLARIFICATION`。

## 编译与执行安全

```mermaid
flowchart LR
    Q["自然语言"] --> P["本地语义解析"]
    P --> V["目录与组合验证"]
    V --> C["固定模板编译"]
    C --> A["单 SELECT 审计"]
    A --> D["绑定参数"]
    D --> X["SQLite query_only + 超时 + 行数上限"]
```

编译器只选择 YAML 已声明的 `FROM`、JOIN、列和聚合。过滤值使用 `:supplier_id`、`:start_date`、`:limit` 等绑定参数。审计器要求单条 `SELECT`，禁止分号、SQL 注释、DDL/DML、事务语句、`PRAGMA`、`ATTACH`、`load_extension/readfile/writefile` 和白名单外表。执行器开启只读模式，安装进度处理器实现超时，并在返回前裁剪到最大行数。

示例问题“哪个部门的合同总金额最高？”只会产生：

```sql
SELECT d.id AS department_id,
       d.name AS department,
       SUM(c.amount) AS contract_amount
FROM contracts c
JOIN departments d ON c.department_id = d.id
GROUP BY d.id, d.name
ORDER BY contract_amount DESC
LIMIT :limit
```

SQL、绑定参数、计划、结果列、执行耗时和答案摘要都进入统一响应，因此 UI 可以解释“为何执行”而不隐藏执行边界。
