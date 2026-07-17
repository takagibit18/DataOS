import fs from "node:fs/promises";
import path from "node:path";

import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";


const root = path.resolve(process.cwd());
const outputDir = path.resolve(process.argv[2] ?? path.join(root, "data", "raw"));
const qaDir = path.resolve(process.argv[3] ?? path.join(root, "artifacts", "qa", "xlsx"));
await fs.mkdir(outputDir, { recursive: true });
await fs.mkdir(qaDir, { recursive: true });

const workbook = Workbook.create();
const scores = workbook.worksheets.add("评测补充数据");
scores.showGridLines = false;
scores.freezePanes.freezeRows(1);
const scoreRows = [
  ["supplier_alias", "evaluation_date", "technical_score", "delivery_score", "overall_score", "source_version"],
  ["Stellar Data", new Date("2026-05-20"), 96, 91, 94, "2026.2"],
  ["云岚智算", new Date("2026-05-20"), 93, 88, 91, "2026.2"],
  ["远衡软件", new Date("2026-05-20"), 90, 85, 88, "2026.2"],
  ["经纬联创", new Date("2026-05-20"), 88, 83, 86, "2026.2"],
  ["柏舟信息", new Date("2026-05-20"), 86, 81, 84, "2026.2"],
  ["蓝穹安全", new Date("2026-05-20"), 92, 87, 90, "2026.2"],
  ["凌波云服", new Date("2026-05-20"), 89, 84, 87, "2026.2"],
  ["启明集成", new Date("2026-05-20"), 87, 82, 85, "2026.2"],
  ["磐石数据库", new Date("2026-05-20"), 91, 86, 89, "2026.2"],
  ["常青咨询", new Date("2026-05-20"), 84, 79, 82, "2026.2"],
];
scores.getRange("A1:F11").values = scoreRows;
scores.getRange("A1:F1").format = {
  fill: "#0B2545",
  font: { bold: true, color: "#FFFFFF" },
  wrapText: true,
  verticalAlignment: "center",
};
scores.getRange("A2:F11").format.borders = {
  preset: "inside",
  style: "thin",
  color: "#D9E2EC",
};
scores.getRange("B2:B11").format.numberFormat = "yyyy-mm-dd";
scores.getRange("C2:E11").format.numberFormat = "0.0";
scores.getRange("A1:A11").format.columnWidth = 22;
scores.getRange("B1:B11").format.columnWidth = 15;
scores.getRange("C1:E11").format.columnWidth = 17;
scores.getRange("F1:F11").format.columnWidth = 16;
scores.getRange("C2:E11").conditionalFormats.add("colorScale", {
  colors: ["#FEE2E2", "#FEF3C7", "#DCFCE7"],
  thresholds: ["min", "50%", "max"],
});
scores.tables.add("A1:F11", true, "EvaluationSupplementTable");

const conflicts = workbook.worksheets.add("版本冲突记录");
conflicts.showGridLines = false;
conflicts.freezePanes.freezeRows(1);
const conflictRows = [
  ["entity_alias", "field", "raw_value", "standard_value", "source", "priority", "updated_at", "adopted", "reason"],
  ["星海数科", "contract_amount", "1.8亿元", 180000000, "contract-v2", 90, new Date("2026-06-01"), false, "lower_source_priority"],
  ["Stellar Data", "contract_amount", "1800万元", 18000000, "erp", 100, new Date("2026-05-20"), true, "higher_source_priority"],
  ["云岚智算", "delivery_status", "完成", "COMPLETED", "test-report", 70, new Date("2026-06-10"), false, "older_source_update"],
  ["Cloudridge Compute", "delivery_status", "已完成", "COMPLETED", "erp", 70, new Date("2026-06-15"), true, "newer_source_update"],
  ["远衡软件", "service_score", "", "", "legacy-import", 40, new Date("2026-04-01"), false, "missing_field"],
];
conflicts.getRange("A1:I6").values = conflictRows;
conflicts.getRange("A1:I1").format = {
  fill: "#2E74B5",
  font: { bold: true, color: "#FFFFFF" },
  wrapText: true,
};
conflicts.getRange("A2:I6").format.borders = {
  preset: "inside",
  style: "thin",
  color: "#D9E2EC",
};
conflicts.getRange("D2:D6").format.numberFormat = "#,##0";
conflicts.getRange("F2:F6").format.numberFormat = "0";
conflicts.getRange("G2:G6").format.numberFormat = "yyyy-mm-dd";
conflicts.getRange("A1:A6").format.columnWidth = 22;
conflicts.getRange("B1:B6").format.columnWidth = 20;
conflicts.getRange("C1:E6").format.columnWidth = 19;
conflicts.getRange("F1:H6").format.columnWidth = 14;
conflicts.getRange("I1:I6").format.columnWidth = 24;
conflicts.tables.add("A1:I6", true, "ConflictRecordTable");

const scoreInspect = await workbook.inspect({
  kind: "table",
  range: "评测补充数据!A1:F11",
  include: "values,formulas",
  tableMaxRows: 12,
  tableMaxCols: 8,
});
const formulaErrors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 100 },
  summary: "sample workbook formula error scan",
});

for (const sheetName of ["评测补充数据", "版本冲突记录"]) {
  const preview = await workbook.render({ sheetName, autoCrop: "all", scale: 1.5, format: "png" });
  const bytes = new Uint8Array(await preview.arrayBuffer());
  await fs.writeFile(path.join(qaDir, `${sheetName}.png`), bytes);
}

const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(path.join(outputDir, "evaluation-supplement.xlsx"));

const csvRows = [
  ["supplier_alias", "contract_amount_raw", "payment_ratio_raw", "source_version", "missing_note"],
  ["星海数科", "1800万元", "80%", "erp-2026.06", ""],
  ["Cloudridge Compute", "0.32亿元", "0.80", "erp-2026.06", ""],
  ["远衡软件", "15000000 CNY", "75%", "legacy-2026.05", "service_score missing"],
  ["经纬联创", "1200万", "0.8", "erp-2026.06", ""],
];
const escapeCsv = (value) => {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
};
const csvText = csvRows.map((row) => row.map(escapeCsv).join(",")).join("\r\n") + "\r\n";
const csvWorkbook = await Workbook.fromCSV(csvText, { sheetName: "合同来源冲突" });
const csvInspect = await csvWorkbook.inspect({
  kind: "table",
  range: "合同来源冲突!A1:E5",
  include: "values",
  tableMaxRows: 6,
  tableMaxCols: 6,
});
await fs.writeFile(path.join(outputDir, "contract-source-conflicts.csv"), `\uFEFF${csvText}`, "utf8");

const manifestPath = path.join(outputDir, "document_manifest.json");
const manifest = JSON.parse(await fs.readFile(manifestPath, "utf8"));
const additions = [
  {
    file_name: "evaluation-supplement.xlsx",
    metadata: {
      supplier_name: null,
      product_name: null,
      document_type: "EVALUATION_DATA",
      document_version: "2026.2",
      data_time: "2026-05-20T00:00:00",
      access_tags: ["procurement", "public-demo"],
      business_domain: "supplier-governance",
    },
  },
  {
    file_name: "contract-source-conflicts.csv",
    metadata: {
      supplier_name: null,
      product_name: null,
      document_type: "SOURCE_CONFLICT",
      document_version: "2026.06",
      data_time: "2026-06-30T00:00:00",
      access_tags: ["procurement", "public-demo"],
      business_domain: "supplier-governance",
    },
  },
];
const replacedNames = new Set(additions.map((entry) => entry.file_name));
const mergedManifest = manifest.filter((entry) => !replacedNames.has(entry.file_name)).concat(additions);
await fs.writeFile(manifestPath, JSON.stringify(mergedManifest, null, 2), "utf8");

console.log(JSON.stringify({
  xlsx: path.join(outputDir, "evaluation-supplement.xlsx"),
  csv: path.join(outputDir, "contract-source-conflicts.csv"),
  scoreInspect: scoreInspect.ndjson,
  formulaErrors: formulaErrors.ndjson,
  csvInspect: csvInspect.ndjson,
}));
