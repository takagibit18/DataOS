import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { QueryPage } from "./QueryPage";

it("submits a preset question and displays the grounded response", async () => {
  const client = {
    query: vi.fn().mockResolvedValue({
      answer: "技术创新部的合同金额为 74000000。",
      query_mode: "STRUCTURED",
      confidence: 0.95,
      structured_result: {
        columns: ["department", "contract_amount"],
        rows: [{ department: "技术创新部", contract_amount: 74000000 }],
        summary: "返回 1 行",
        execution_ms: 0.8,
      },
      semantic_query_plan: null,
      generated_sql: "SELECT SUM(amount) FROM contracts LIMIT :limit",
      sql_parameters: { limit: 1 },
      citations: [],
      retrieved_chunks: [],
      warnings: [],
      no_answer_reason: null,
      trace_id: "trace-query-page",
      latency: { total_ms: 3.2, stages: {} },
    }),
  };
  const user = userEvent.setup();
  render(<QueryPage client={client as never} />);

  await user.click(screen.getByRole("button", { name: "合同额最高部门" }));
  await user.click(screen.getByRole("button", { name: "执行可信问数" }));

  expect(client.query).toHaveBeenCalledWith("哪个部门的合同总金额最高？");
  expect(await screen.findByText(/74000000/)).toBeInTheDocument();
});
