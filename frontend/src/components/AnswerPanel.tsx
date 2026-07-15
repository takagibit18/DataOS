import { CitationList } from "./CitationList";
import { StatusBadge } from "./StatusBadge";
import { StructuredResult } from "./StructuredResult";
import type { QueryResponse } from "../types/api";

interface AnswerPanelProps {
  response: QueryResponse;
}

function formatValue(value: unknown) {
  return typeof value === "string" ? value : JSON.stringify(value);
}

export function AnswerPanel({ response }: AnswerPanelProps) {
  const plan = response.semantic_query_plan;
  return (
    <article className="answer-panel" aria-live="polite">
      <header className="answer-header">
        <div>
          <p className="section-kicker">TRUSTED ANSWER</p>
          <h2>问数结论</h2>
        </div>
        <div className="answer-meta">
          <StatusBadge status={response.query_mode} />
          <span className="confidence-value">{Math.round(response.confidence * 100)}%</span>
          <span className="microcopy">{response.latency.total_ms.toFixed(1)} ms</span>
        </div>
      </header>

      <div className={`answer-copy ${response.query_mode === "NO_ANSWER" ? "answer-refusal" : ""}`}>
        <span className="answer-mark" aria-hidden="true">答</span>
        <p>{response.answer}</p>
      </div>

      {response.no_answer_reason && (
        <div className="reason-callout" role="status">
          <strong>拒答依据</strong>
          <span>{response.no_answer_reason}</span>
        </div>
      )}

      {response.warnings.length > 0 && (
        <div className="warning-list">
          {response.warnings.map((warning) => (
            <p key={warning}>注意 · {warning}</p>
          ))}
        </div>
      )}

      {plan && (
        <section className="result-section plan-section" aria-labelledby="query-plan-title">
          <div className="section-heading-row">
            <div>
              <p className="section-kicker">SEMANTIC QUERY PLAN</p>
              <h3 id="query-plan-title">查询依据</h3>
            </div>
            <span className="count-pill">LIMIT {plan.limit}</span>
          </div>
          <div className="plan-grid">
            <div><span>指标</span><strong>{plan.metric}</strong></div>
            <div><span>聚合</span><strong>{plan.aggregation}</strong></div>
            <div><span>维度</span><strong>{plan.dimensions.join(" · ") || "全局"}</strong></div>
            <div>
              <span>时间</span>
              <strong>
                {plan.time_range
                  ? `${plan.time_range.start} → ${plan.time_range.end}`
                  : "不限"}
              </strong>
            </div>
          </div>
          {plan.filters.length > 0 && (
            <div className="filter-row">
              {plan.filters.map((filter) => (
                <code key={`${filter.field}-${formatValue(filter.value)}`}>
                  {filter.field} {filter.operator} {formatValue(filter.value)}
                </code>
              ))}
            </div>
          )}
          <ul className="rationale-list">
            {plan.rationale.map((reason) => <li key={reason}>{reason}</li>)}
          </ul>
        </section>
      )}

      {response.structured_result && <StructuredResult result={response.structured_result} />}

      {response.generated_sql && (
        <details className="sql-disclosure" open>
          <summary>安全 SQL 与绑定参数</summary>
          <pre><code>{response.generated_sql}</code></pre>
          <div className="parameter-row">
            {Object.entries(response.sql_parameters).map(([key, value]) => (
              <code key={key}>:{key} = {formatValue(value)}</code>
            ))}
          </div>
        </details>
      )}

      <CitationList citations={response.citations} />

      <footer className="trace-footer">
        <span>TRACE</span>
        <code>{response.trace_id}</code>
        <span>{Object.keys(response.latency.stages).length} stages</span>
      </footer>
    </article>
  );
}
