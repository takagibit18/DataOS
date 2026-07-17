import { ChangeEvent, DragEvent, FormEvent, useEffect, useState } from "react";

import { StatusBadge } from "../components/StatusBadge";
import { dataOSClient, type DataOSClient } from "../services/api";
import type {
  BatchIngestionResult,
  DocumentSummary,
  UploadMetadata,
} from "../types/api";

interface IngestionPageProps {
  client?: DataOSClient;
}

const defaultMetadata: UploadMetadata = {
  supplier_name: "",
  product_name: "",
  document_type: "TEST_REPORT",
  document_version: "1.0",
  access_tags: "procurement,public-demo",
  business_domain: "supplier-governance",
};

export function IngestionPage({ client = dataOSClient }: IngestionPageProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [metadata, setMetadata] = useState(defaultMetadata);
  const [result, setResult] = useState<BatchIngestionResult | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void client.listDocuments()
      .then((response) => setDocuments(response.items))
      .catch(() => setError("暂时无法读取已治理文档。"));
  }, [client]);

  function updateFiles(list: FileList | null) {
    if (list) setFiles(Array.from(list));
  }

  function updateMetadata(field: keyof UploadMetadata, value: string) {
    setMetadata((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!files.length || busy) {
      setError("请选择至少一个支持的文件。");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const ingestion = await client.uploadFiles(files, metadata);
      setResult(ingestion);
      const refreshed = await client.listDocuments();
      setDocuments(refreshed.items);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "摄取失败，请检查文件。")
    } finally {
      setBusy(false);
    }
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    updateFiles(event.dataTransfer.files);
  }

  return (
    <div className="page-stack">
      <header className="page-intro">
        <div>
          <p className="eyebrow">MULTI-SOURCE INGESTION</p>
          <h1>让每份材料都能被治理与追溯</h1>
          <p>统一接入 PDF、Word、Excel、CSV 与文本，自动完成安全校验、解析和实体对齐。</p>
        </div>
        <div className="format-strip" aria-label="支持格式">
          {['PDF', 'DOCX', 'XLSX', 'CSV', 'TXT', 'MD'].map((format) => (
            <span key={format}>{format}</span>
          ))}
        </div>
      </header>

      <div className="ingestion-layout">
        <form className="surface-card ingestion-form" onSubmit={submit}>
          <div className="section-heading-row">
            <div><p className="section-kicker">UPLOAD BATCH</p><h2>新建摄取任务</h2></div>
            <span className="microcopy">最大 20 MiB / 文件</span>
          </div>
          <label
            className={`drop-zone${dragging ? " drop-zone-active" : ""}`}
            onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
          >
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.xlsx,.csv,.txt,.md"
              aria-label="选择文件"
              onChange={(event: ChangeEvent<HTMLInputElement>) => updateFiles(event.target.files)}
            />
            <span className="upload-glyph" aria-hidden="true">↥</span>
            <strong>拖放文件到这里，或点击选择</strong>
            <small>文件将先通过扩展名、MIME、大小与内容签名校验</small>
          </label>
          {files.length > 0 && (
            <div className="selected-files">
              {files.map((file) => (
                <div key={`${file.name}-${file.size}`}>
                  <span>{file.name}</span>
                  <small>{(file.size / 1024).toFixed(1)} KiB</small>
                </div>
              ))}
            </div>
          )}
          <div className="form-grid">
            <label>供应商名称或别名
              <input value={metadata.supplier_name} onChange={(e) => updateMetadata("supplier_name", e.target.value)} placeholder="Stellar Data" />
            </label>
            <label>产品名称或别名
              <input value={metadata.product_name} onChange={(e) => updateMetadata("product_name", e.target.value)} placeholder="Atlas Governance" />
            </label>
            <label>文档类型
              <select value={metadata.document_type} onChange={(e) => updateMetadata("document_type", e.target.value)}>
                <option>TEST_REPORT</option><option>TECHNICAL_PLAN</option><option>PRODUCT_BRIEF</option><option>REFERENCE_NOTE</option><option>OTHER</option>
              </select>
            </label>
            <label>来源版本
              <input value={metadata.document_version} onChange={(e) => updateMetadata("document_version", e.target.value)} />
            </label>
            <label className="form-span">权限 / 业务标签
              <input value={metadata.access_tags} onChange={(e) => updateMetadata("access_tags", e.target.value)} />
            </label>
          </div>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button full-button" type="submit" disabled={busy}>
            {busy ? "正在校验并摄取…" : "开始安全摄取"}
          </button>
        </form>

        <aside className="surface-card governance-notes">
          <p className="section-kicker">GOVERNANCE CONTROLS</p>
          <h2>接入即治理</h2>
          <ol>
            <li><span>01</span><div><strong>文件安全</strong><p>隔离批次、路径防护、类型与内容签名校验。</p></div></li>
            <li><span>02</span><div><strong>语义归一</strong><p>供应商、产品、金额、枚举和日期对齐 canonical ID。</p></div></li>
            <li><span>03</span><div><strong>全程血缘</strong><p>checksum、版本、ingestion_id、document 与 chunk 串联。</p></div></li>
          </ol>
          <div className="synthetic-note">所有演示材料均为合成数据，不对应任何真实机构。</div>
        </aside>
      </div>

      {result && (
        <section className="surface-card ingestion-result" aria-live="polite">
          <div className="section-heading-row">
            <div><p className="section-kicker">INGESTION RESULT</p><h2>批次处理结果</h2></div>
            <StatusBadge status={result.status} />
          </div>
          <div className="batch-stats">
            <div><span>批次 ID</span><code>{result.ingestion_id}</code></div>
            <div><span>成功</span><strong>{result.succeeded_files}</strong></div>
            <div><span>失败</span><strong>{result.failed_files}</strong></div>
          </div>
          <div className="ingestion-file-results">
            {result.files.map((file) => (
              <article key={file.file_name}>
                <div><strong>{file.file_name}</strong><StatusBadge status={file.status} compact /></div>
                {file.preview && <p>{file.preview}</p>}
                {file.error_message && <p className="form-error">{file.error_code} · {file.error_message}</p>}
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="surface-card lineage-section">
        <div className="section-heading-row">
          <div><p className="section-kicker">NORMALIZED LINEAGE</p><h2>已治理文档</h2></div>
          <span className="count-pill">{documents.length} documents</span>
        </div>
        {documents.length ? (
          <div className="table-scroll">
            <table>
              <thead><tr><th>文档</th><th>canonical supplier</th><th>canonical product</th><th>版本</th><th>解析</th><th>chunks</th></tr></thead>
              <tbody>{documents.map((document) => (
                <tr key={document.id}>
                  <td><strong>{document.file_name}</strong><small>{document.document_type}</small></td>
                  <td><code>{document.supplier_id ?? "—"}</code></td>
                  <td><code>{document.product_id ?? "—"}</code></td>
                  <td>{document.version}</td>
                  <td><StatusBadge status={document.parse_quality} compact /></td>
                  <td>{document.chunk_count}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <p className="empty-copy">尚无已摄取文档。上传样例材料后可在这里查看归一化血缘。</p>}
      </section>
    </div>
  );
}
