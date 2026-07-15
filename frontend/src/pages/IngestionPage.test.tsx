import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { IngestionPage } from "./IngestionPage";

it("shows completed upload status, preview and normalized lineage", async () => {
  const client = {
    uploadFiles: vi.fn().mockResolvedValue({
      ingestion_id: "ingestion-1",
      status: "COMPLETED",
      total_files: 1,
      succeeded_files: 1,
      failed_files: 0,
      files: [
        {
          file_name: "stellar-risk.md",
          status: "SUCCEEDED",
          document_id: "document-1",
          duplicate: false,
          preview: "测试结论：旧版驱动存在兼容性风险。",
          error_code: null,
          error_message: null,
        },
      ],
    }),
    listDocuments: vi.fn().mockResolvedValue({
      items: [
        {
          id: "document-1",
          file_name: "stellar-risk.md",
          file_type: "md",
          document_type: "TEST_REPORT",
          version: "2.0",
          supplier_id: "supplier-stellar",
          product_id: "product-atlas",
          ingestion_id: "ingestion-1",
          parse_quality: "HIGH",
          chunk_count: 1,
          created_at: "2026-07-15T00:00:00",
        },
      ],
    }),
  };
  const user = userEvent.setup();
  render(<IngestionPage client={client as never} />);

  const file = new File(["# 测试\n兼容性风险"], "stellar-risk.md", {
    type: "text/markdown",
  });
  await user.upload(screen.getByLabelText("选择文件"), file);
  await user.type(screen.getByLabelText("供应商名称或别名"), "Stellar Data");
  await user.click(screen.getByRole("button", { name: "开始安全摄取" }));

  expect(await screen.findByText("COMPLETED")).toBeInTheDocument();
  expect(screen.getByText(/旧版驱动存在兼容性风险/)).toBeInTheDocument();
  expect(screen.getByText("supplier-stellar")).toBeInTheDocument();
  expect(screen.getByText("product-atlas")).toBeInTheDocument();
});
