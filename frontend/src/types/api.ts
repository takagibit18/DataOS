export type QueryMode =
  | "STRUCTURED"
  | "UNSTRUCTURED"
  | "HYBRID"
  | "CLARIFICATION"
  | "NO_ANSWER";

export interface QueryFilter {
  field: string;
  operator: string;
  value: string | number | string[];
}

export interface SemanticQueryPlan {
  metric: string;
  aggregation: "COUNT" | "SUM" | "AVG" | "MIN" | "MAX";
  dimensions: string[];
  filters: QueryFilter[];
  time_range: { start: string; end: string } | null;
  order_by: { field: string; direction: "ASC" | "DESC" } | null;
  limit: number;
  rationale: string[];
}

export interface StructuredResult {
  columns: string[];
  rows: Array<Record<string, unknown>>;
  summary: string;
  execution_ms: number;
}

export interface Citation {
  chunk_id: string;
  document_id: string;
  file_name: string;
  source_location: string;
  quote: string;
  supplier_id: string | null;
  product_id: string | null;
  page_number: number | null;
  section: string | null;
}

export interface RetrievedChunk {
  chunk_id: string;
  document_id: string;
  text: string;
  score: number;
  metadata: Record<string, unknown>;
  score_breakdown: Record<string, number>;
}

export interface QueryResponse {
  answer: string;
  query_mode: QueryMode;
  confidence: number;
  structured_result: StructuredResult | null;
  semantic_query_plan: SemanticQueryPlan | null;
  generated_sql: string | null;
  sql_parameters: Record<string, unknown>;
  citations: Citation[];
  retrieved_chunks: RetrievedChunk[];
  warnings: string[];
  no_answer_reason: string | null;
  trace_id: string;
  latency: { total_ms: number; stages: Record<string, number> };
}

export interface IngestionFileResult {
  file_name: string;
  status: string;
  document_id: string | null;
  duplicate: boolean;
  preview: string;
  error_code: string | null;
  error_message: string | null;
}

export interface BatchIngestionResult {
  ingestion_id: string;
  status: string;
  total_files: number;
  succeeded_files: number;
  failed_files: number;
  files: IngestionFileResult[];
}

export interface UploadMetadata {
  supplier_name?: string;
  product_name?: string;
  document_type: string;
  document_version: string;
  access_tags: string;
  business_domain: string;
}

export interface DocumentSummary {
  id: string;
  file_name: string;
  file_type: string;
  document_type: string;
  version: string;
  supplier_id: string | null;
  product_id: string | null;
  ingestion_id: string;
  parse_quality: string;
  chunk_count: number;
  created_at: string;
}

export interface RetrievalMetrics {
  mrr: number;
  recall_at_k: number;
  precision_at_1: number;
  evidence_hit: number;
  false_recall: number;
}

export interface AnswerMetrics {
  answer_keyword_recall: number;
  answer_correctness: number;
  citation_precision: number;
  citation_coverage: number;
  refusal_accuracy: number;
  sql_safety: number;
  sql_execution_success: number;
  router_accuracy: number;
  mode_accuracy: number;
}

export interface EvaluationCase {
  id: string;
  category: string;
  question: string;
  expected_route: QueryMode;
  actual_route: QueryMode;
  expected_mode: QueryMode;
  actual_mode: QueryMode;
  answer: string;
  retrieved_chunk_ids: string[];
  relevant_chunk_ids: string[];
  citation_chunk_ids: string[];
  generated_sql: string | null;
  retrieval: RetrievalMetrics;
  answer_metrics: AnswerMetrics;
  passed: boolean;
}

export interface AggregateMetrics {
  mrr: number;
  recall_at_k: number;
  precision_at_1: number;
  evidence_hit_rate: number;
  false_recall_rate: number;
  answer_keyword_recall: number;
  answer_correctness: number;
  citation_precision: number;
  citation_coverage: number;
  refusal_accuracy: number;
  sql_safety: number;
  sql_execution_success: number;
  router_accuracy: number;
  mode_accuracy: number;
  case_pass_rate: number;
}

export interface EvaluationRun {
  file_name?: string;
  generated_at?: string;
  dataset_hash: string;
  seed: number;
  strategy: "bm25" | "hybrid";
  configuration: {
    top_k?: number;
    min_score?: number;
    corpus_documents?: number;
    corpus_chunks: number;
    corpus_hash?: string;
    retrieval_components: string[];
    [key: string]: unknown;
  };
  aggregate: AggregateMetrics;
  cases: EvaluationCase[];
}

export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: unknown;
    trace_id: string;
  };
}
