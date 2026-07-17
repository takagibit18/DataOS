import type { Citation } from "../types/api";

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  if (!citations.length) return null;
  return (
    <section className="result-section" aria-labelledby="citation-title">
      <div className="section-heading-row">
        <div>
          <p className="section-kicker">VERIFIED EVIDENCE</p>
          <h3 id="citation-title">来源引用</h3>
        </div>
        <span className="count-pill">{citations.length} 条</span>
      </div>
      <div className="citation-list">
        {citations.map((citation, index) => (
          <article className="citation-card" key={`${citation.chunk_id}-${citation.quote}`}>
            <div className="citation-index" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </div>
            <div>
              <div className="citation-meta">
                <strong>{citation.file_name}</strong>
                <span>
                  {citation.page_number ? `第 ${citation.page_number} 页` : citation.source_location}
                </span>
              </div>
              {citation.section && <p className="citation-section">{citation.section}</p>}
              <blockquote>{citation.quote}</blockquote>
              <code className="chunk-id">{citation.chunk_id}</code>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
