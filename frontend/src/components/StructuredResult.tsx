import type { StructuredResult as StructuredResultValue } from "../types/api";

interface StructuredResultProps {
  result: StructuredResultValue;
}

function formatCell(value: unknown) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") return value.toLocaleString("zh-CN");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function StructuredResult({ result }: StructuredResultProps) {
  return (
    <section className="result-section" aria-labelledby="structured-result-title">
      <div className="section-heading-row">
        <div>
          <p className="section-kicker">STRUCTURED RESULT</p>
          <h3 id="structured-result-title">结构化结果</h3>
        </div>
        <span className="microcopy">{result.execution_ms.toFixed(2)} ms</span>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {result.columns.map((column) => (
                <th key={column} scope="col">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, index) => (
              <tr key={`${index}-${result.columns.join("-")}`}>
                {result.columns.map((column) => (
                  <td key={column}>{formatCell(row[column])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="table-summary">{result.summary}</p>
    </section>
  );
}
