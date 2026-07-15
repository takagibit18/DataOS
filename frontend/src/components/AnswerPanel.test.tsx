import { render, screen } from "@testing-library/react";

import { AnswerPanel } from "./AnswerPanel";

const response = {
  answer: "云岚智算有限公司的合同金额为 32000000。文档显示交付依赖定制网关。",
  query_mode: "HYBRID",
  confidence: 0.95,
  structured_result: {
    columns: ["supplier_id", "supplier", "contract_amount"],
    rows: [
      {
        supplier_id: "supplier-cloudridge",
        supplier: "云岚智算有限公司",
        contract_amount: 32000000,
      },
    ],
    summary: "返回 1 行",
    execution_ms: 1.2,
  },
  semantic_query_plan: {
    metric: "contract_amount",
    aggregation: "SUM",
    dimensions: ["supplier"],
    filters: [],
    time_range: null,
    order_by: { field: "contract_amount", direction: "DESC" },
    limit: 1,
    rationale: ["已识别指标：合同金额"],
  },
  generated_sql:
    "SELECT s.canonical_name AS supplier, SUM(c.amount) AS contract_amount FROM contracts c JOIN suppliers s ON c.supplier_id = s.id GROUP BY s.canonical_name LIMIT :limit",
  sql_parameters: { limit: 1 },
  citations: [
    {
      chunk_id: "chunk-cloudridge-risk",
      document_id: "doc-cloudridge-test",
      file_name: "cloudridge-nimbus-test-report-v1.pdf",
      source_location: "page:1",
      quote: "交付依赖定制网关，可能延期 3 周。",
      supplier_id: "supplier-cloudridge",
      product_id: null,
      page_number: 1,
      section: "主要交付风险",
    },
  ],
  retrieved_chunks: [],
  warnings: [],
  no_answer_reason: null,
  trace_id: "trace-12345678",
  latency: { total_ms: 18.2, stages: { route: 0.2, sql_execute: 1.2 } },
};

it("shows mode, confidence, SQL, structured rows and citations", () => {
  render(<AnswerPanel response={response as never} />);

  expect(screen.getByText("HYBRID")).toBeInTheDocument();
  expect(screen.getByText("95%")).toBeInTheDocument();
  expect(screen.getByText(/SELECT s\.canonical_name/)).toBeInTheDocument();
  expect(screen.getAllByText("云岚智算有限公司").length).toBeGreaterThan(0);
  expect(screen.getByText("cloudridge-nimbus-test-report-v1.pdf")).toBeInTheDocument();
  expect(screen.getAllByText(/交付依赖定制网关/).length).toBeGreaterThan(0);
});

it("renders an explicit no-answer reason", () => {
  render(
    <AnswerPanel
      response={{
        ...response,
        answer: "现有数据和文档中没有足够证据回答该问题。",
        query_mode: "NO_ANSWER",
        confidence: 0,
        structured_result: null,
        semantic_query_plan: null,
        generated_sql: null,
        citations: [],
        no_answer_reason: "检索未返回满足阈值的证据。",
      } as never}
    />,
  );

  expect(screen.getByText("NO_ANSWER")).toBeInTheDocument();
  expect(screen.getByText(/检索未返回满足阈值/)).toBeInTheDocument();
});
