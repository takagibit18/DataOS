import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { EvaluationPage } from "./EvaluationPage";

const baseline = {
  file_name: "baseline.json",
  dataset_hash: "hash-123",
  seed: 20260715,
  strategy: "bm25",
  configuration: { corpus_chunks: 47, retrieval_components: ["bm25"] },
  aggregate: {
    mrr: 0.75,
    recall_at_k: 0.75,
    precision_at_1: 0.75,
    evidence_hit_rate: 0.75,
    false_recall_rate: 0,
    answer_keyword_recall: 0.85,
    answer_correctness: 0.8,
    citation_precision: 0.87,
    citation_coverage: 0.78,
    refusal_accuracy: 1,
    sql_safety: 1,
    sql_execution_success: 1,
    router_accuracy: 1,
    mode_accuracy: 1,
    case_pass_rate: 0.8,
  },
  cases: [
    {
      id: "comparison-case",
      category: "supplier_comparison",
      question: "两家供应商离线风险有什么差异？",
      expected_route: "UNSTRUCTURED",
      actual_route: "UNSTRUCTURED",
      expected_mode: "UNSTRUCTURED",
      actual_mode: "UNSTRUCTURED",
      answer: "仅命中部分证据",
      retrieved_chunk_ids: [],
      relevant_chunk_ids: ["c1"],
      citation_chunk_ids: [],
      generated_sql: null,
      retrieval: {
        mrr: 0,
        recall_at_k: 0,
        precision_at_1: 0,
        evidence_hit: 0,
        false_recall: 0,
      },
      answer_metrics: {
        answer_keyword_recall: 0,
        answer_correctness: 0,
        citation_precision: 0,
        citation_coverage: 0,
        refusal_accuracy: 1,
        sql_safety: 1,
        sql_execution_success: 1,
        router_accuracy: 1,
        mode_accuracy: 1,
      },
      passed: false,
    },
  ],
};

it("shows measured metrics and failed cases", async () => {
  const client = {
    listEvaluations: vi.fn().mockResolvedValue({ items: [baseline] }),
    runEvaluation: vi.fn(),
  };
  render(<EvaluationPage client={client as never} />);

  expect((await screen.findAllByText("75.0%")).length).toBeGreaterThan(0);
  expect(screen.getByText("supplier_comparison")).toBeInTheDocument();
  expect(screen.getByText(/两家供应商离线风险/)).toBeInTheDocument();
  expect(screen.getByText("47 chunks")).toBeInTheDocument();
  expect(screen.getByText("引用覆盖率")).toBeInTheDocument();
  expect(screen.getByText("结构化执行")).toBeInTheDocument();
});

it("can run the optimized evaluation from the UI", async () => {
  const optimized = {
    ...baseline,
    file_name: "hybrid.json",
    strategy: "hybrid",
    aggregate: { ...baseline.aggregate, recall_at_k: 0.8333 },
  };
  const client = {
    listEvaluations: vi.fn().mockResolvedValue({ items: [] }),
    runEvaluation: vi.fn().mockResolvedValue(optimized),
  };
  const user = userEvent.setup();
  render(<EvaluationPage client={client as never} />);

  await user.click(screen.getByRole("button", { name: "运行混合检索评估" }));

  expect(client.runEvaluation).toHaveBeenCalledWith("hybrid");
  expect(await screen.findByText("83.3%")).toBeInTheDocument();
});
