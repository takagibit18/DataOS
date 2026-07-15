import { FormEvent, useState } from "react";

import { AnswerPanel } from "../components/AnswerPanel";
import { dataOSClient, type DataOSClient } from "../services/api";
import type { QueryResponse } from "../types/api";

const presets = [
  {
    label: "上半年供应商 Top 3",
    question: "2026年上半年综合评分最高的三家供应商是谁？",
    kind: "STRUCTURED",
  },
  {
    label: "合同额最高部门",
    question: "哪个部门的合同总金额最高？",
    kind: "STRUCTURED",
  },
  {
    label: "星海产品优势",
    question: "星海数科产品有什么独特优势？",
    kind: "RAG",
  },
  {
    label: "最高合同供应商风险",
    question: "合同金额最高的供应商在测试报告中有哪些交付风险？",
    kind: "HYBRID",
  },
  {
    label: "无答案验证",
    question: "火星量子传送门专利编号是什么？",
    kind: "REFUSAL",
  },
];

interface QueryPageProps {
  client?: DataOSClient;
}

export function QueryPage({ client = dataOSClient }: QueryPageProps) {
  const [question, setQuestion] = useState(presets[3].question);
  const [response, setResponse] = useState<QueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      setResponse(await client.query(question.trim()));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "问数请求失败，请稍后重试。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-stack">
      <header className="page-intro query-intro">
        <div>
          <p className="eyebrow">INTELLIGENT QUERY</p>
          <h1>从业务问题，到可追溯答案</h1>
          <p>
            系统会自动选择安全 SQL、文档检索或融合链路，并保留每一步查询依据。
          </p>
        </div>
        <div className="trust-summary" aria-label="可信能力摘要">
          <div><strong>5</strong><span>问数模式</span></div>
          <div><strong>47</strong><span>评估 chunks</span></div>
          <div><strong>0%</strong><span>无答案误召回</span></div>
        </div>
      </header>

      <section className="query-console">
        <div className="query-console-topline">
          <span><i aria-hidden="true" /> LOCAL · OFFLINE READY</span>
          <span>规则语义层 / BM25 + Hash Vector / 可验证引用</span>
        </div>
        <form onSubmit={submit}>
          <label htmlFor="business-question">业务问题</label>
          <div className="question-input-row">
            <textarea
              id="business-question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              rows={3}
              placeholder="例如：合同金额最高的供应商在测试报告中有哪些交付风险？"
            />
            <button className="primary-button query-submit" type="submit" disabled={loading}>
              {loading ? <span className="spinner" aria-label="正在执行" /> : "执行可信问数"}
              {!loading && <span aria-hidden="true">→</span>}
            </button>
          </div>
        </form>
        <div className="preset-area">
          <span>演示问题</span>
          <div className="preset-list">
            {presets.map((preset) => (
              <button
                type="button"
                key={preset.label}
                aria-label={preset.label}
                onClick={() => setQuestion(preset.question)}
                className={question === preset.question ? "preset-active" : ""}
              >
                <small>{preset.kind}</small>
                {preset.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {error && <div className="error-banner" role="alert">{error}</div>}

      {response ? (
        <AnswerPanel response={response} />
      ) : (
        <section className="empty-answer-state">
          <div className="pipeline-visual" aria-label="问数处理链路">
            {[
              ["01", "问题路由", "识别结构化 / RAG / 融合"],
              ["02", "受控执行", "Query Plan 与元数据过滤"],
              ["03", "证据校验", "引用覆盖与无答案判断"],
            ].map(([index, title, copy]) => (
              <div key={index}>
                <span>{index}</span>
                <strong>{title}</strong>
                <p>{copy}</p>
              </div>
            ))}
          </div>
          <p>选择一个演示问题，查看完整的数据链路与证据。</p>
        </section>
      )}
    </div>
  );
}
