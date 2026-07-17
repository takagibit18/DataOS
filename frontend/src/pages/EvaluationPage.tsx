import { useEffect, useState } from "react";

import { MetricCards, type MetricCardValue } from "../components/MetricCards";
import { StatusBadge } from "../components/StatusBadge";
import { dataOSClient, type DataOSClient } from "../services/api";
import type { EvaluationRun } from "../types/api";

interface EvaluationPageProps { client?: DataOSClient }

export function EvaluationPage({ client = dataOSClient }: EvaluationPageProps) {
  const [runs, setRuns] = useState<EvaluationRun[]>([]);
  const [activeStrategy, setActiveStrategy] = useState<"bm25" | "hybrid">("hybrid");
  const [running, setRunning] = useState<"bm25" | "hybrid" | null>(null);
  const [onlyFailures, setOnlyFailures] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void client.listEvaluations().then(({ items }) => {
      setRuns(items);
      if (!items.some((run) => run.strategy === "hybrid") && items[0]) {
        setActiveStrategy(items[0].strategy);
      }
    }).catch(() => setError("暂时无法读取评估产物。"));
  }, [client]);

  const active = runs.find((run) => run.strategy === activeStrategy) ?? runs[0];
  const baseline = runs.find((run) => run.strategy === "bm25");
  const optimized = runs.find((run) => run.strategy === "hybrid");

  async function run(strategy: "bm25" | "hybrid") {
    setRunning(strategy); setError(null);
    try {
      const next = await client.runEvaluation(strategy);
      setRuns((current) => [...current.filter((item) => item.strategy !== strategy), next]);
      setActiveStrategy(strategy);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "评估运行失败。")
    } finally { setRunning(null); }
  }

  const metrics: MetricCardValue[] = active ? [
    { label: "Recall@K", value: active.aggregate.recall_at_k, description: "相关证据召回覆盖" },
    { label: "MRR", value: active.aggregate.mrr, description: "首个相关证据排名" },
    { label: "Precision@1", value: active.aggregate.precision_at_1, description: "首条命中精度" },
    { label: "答案正确率", value: active.aggregate.answer_correctness, description: "预声明事实完整命中" },
    { label: "引用正确率", value: active.aggregate.citation_precision, description: "引用 chunk 与黄金集一致" },
    { label: "引用覆盖率", value: active.aggregate.citation_coverage, description: "黄金证据被引用覆盖" },
    { label: "拒答准确率", value: active.aggregate.refusal_accuracy, description: "无答案与错误前提" },
    { label: "结构化执行", value: active.aggregate.sql_execution_success, description: "安全 SQL 成功返回结果" },
    { label: "误召回率", value: active.aggregate.false_recall_rate, description: "无答案问题误召回", inverse: true },
  ] : [];
  const visibleCases = active?.cases.filter((item) => !onlyFailures || !item.passed) ?? [];
  const recallDelta = baseline && optimized
    ? optimized.aggregate.recall_at_k - baseline.aggregate.recall_at_k : null;
  const falseRecallDelta = baseline && optimized
    ? optimized.aggregate.false_recall_rate - baseline.aggregate.false_recall_rate : null;
  const adopted = recallDelta !== null && falseRecallDelta !== null && recallDelta > 0 && falseRecallDelta <= 0;

  return (
    <div className="page-stack">
      <header className="page-intro evaluation-intro">
        <div><p className="eyebrow">RAG EVALUATION LAB</p><h1>让每次“优化”都有数据证据</h1><p>固定黄金集、语料哈希和随机种子，对照检索处理栈的真实差异。</p></div>
        <div className="evaluation-actions">
          <button className="secondary-button" onClick={() => void run("bm25")} disabled={running !== null}>{running === "bm25" ? "运行中…" : "运行 BM25 基线"}</button>
          <button className="primary-button" onClick={() => void run("hybrid")} disabled={running !== null}>{running === "hybrid" ? "运行中…" : "运行混合检索评估"}</button>
        </div>
      </header>
      {error && <div className="error-banner" role="alert">{error}</div>}

      {baseline && optimized && (
        <section className={`experiment-verdict ${adopted ? "verdict-adopt" : "verdict-reject"}`}>
          <div><span>实验结论</span><strong>{adopted ? "采用混合检索栈" : "暂不采用"}</strong></div>
          <p>Recall@K <b>{recallDelta! >= 0 ? "+" : ""}{(recallDelta! * 100).toFixed(2)} pp</b>，无答案误召回 <b>{falseRecallDelta! >= 0 ? "+" : ""}{(falseRecallDelta! * 100).toFixed(2)} pp</b>。</p>
        </section>
      )}

      <section className="surface-card evaluation-workbench">
        <div className="evaluation-tabs" role="tablist" aria-label="评估运行">
          {runs.map((run) => (
            <button role="tab" aria-selected={active?.strategy === run.strategy} key={run.strategy} onClick={() => setActiveStrategy(run.strategy)}>
              <StatusBadge status={run.strategy === "bm25" ? "BASELINE" : "OPTIMIZED"} compact />
              <span>{run.strategy === "bm25" ? "BM25 基线" : "混合检索栈"}</span>
            </button>
          ))}
          {active && <code className="dataset-chip">{active.configuration.corpus_chunks} chunks</code>}
        </div>
        {active ? (
          <>
            <MetricCards metrics={metrics} />
            <div className="run-metadata">
              <span>dataset <code>{active.dataset_hash.slice(0, 12)}</code></span>
              <span>seed <code>{active.seed}</code></span>
              <span>stack <code>{active.configuration.retrieval_components.join(" + ")}</code></span>
            </div>
            <div className="case-toolbar">
              <div><p className="section-kicker">PER-QUESTION RESULTS</p><h2>逐问题评估</h2></div>
              <label><input type="checkbox" checked={onlyFailures} onChange={(e) => setOnlyFailures(e.target.checked)} />只看失败样例</label>
            </div>
            <div className="case-list">
              {visibleCases.map((item) => (
                <details key={item.id} className={`case-row ${item.passed ? "case-pass" : "case-fail"}`}>
                  <summary>
                    <span className="case-state">{item.passed ? "PASS" : "FAIL"}</span>
                    <span><strong>{item.category}</strong><b>{item.question}</b></span>
                    <span className="case-scores">R@K {(item.retrieval.recall_at_k * 100).toFixed(0)}% · Citation {(item.answer_metrics.citation_precision * 100).toFixed(0)}%</span>
                  </summary>
                  <div className="case-detail">
                    <p><strong>实际模式</strong> {item.actual_mode} <span>期望 {item.expected_mode}</span></p>
                    <p><strong>回答</strong> {item.answer}</p>
                    <p><strong>引用 chunks</strong> {item.citation_chunk_ids.join(", ") || "无"}</p>
                  </div>
                </details>
              ))}
            </div>
          </>
        ) : <div className="empty-evaluation"><strong>尚无评估运行</strong><p>运行 BM25 基线或混合检索评估，结果将来自真实黄金集。</p></div>}
      </section>
    </div>
  );
}
