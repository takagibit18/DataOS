import type {
  BatchIngestionResult,
  DocumentSummary,
  ErrorEnvelope,
  EvaluationRun,
  QueryResponse,
  UploadMetadata,
} from "../types/api";

export interface DataOSClient {
  health(): Promise<{ status: string; mode: string }>;
  query(question: string): Promise<QueryResponse>;
  uploadFiles(files: File[], metadata: UploadMetadata): Promise<BatchIngestionResult>;
  listDocuments(supplierId?: string): Promise<{ items: DocumentSummary[] }>;
  listEvaluations(): Promise<{ items: EvaluationRun[] }>;
  runEvaluation(strategy: "bm25" | "hybrid"): Promise<EvaluationRun>;
}

export class ApiClientError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly traceId: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiClientError";
  }
}

export class ApiClient implements DataOSClient {
  constructor(private readonly baseUrl = "/api/v1") {}

  health() {
    return this.request<{ status: string; mode: string }>("/health");
  }

  query(question: string) {
    return this.request<QueryResponse>("/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
  }

  uploadFiles(files: File[], metadata: UploadMetadata) {
    const form = new FormData();
    for (const file of files) form.append("file", file);
    for (const [key, value] of Object.entries(metadata)) {
      if (value) form.append(key, value);
    }
    return this.request<BatchIngestionResult>("/ingestions", {
      method: "POST",
      body: form,
    });
  }

  listDocuments(supplierId?: string) {
    const query = supplierId ? `?supplier_id=${encodeURIComponent(supplierId)}` : "";
    return this.request<{ items: DocumentSummary[] }>(`/documents${query}`);
  }

  listEvaluations() {
    return this.request<{ items: EvaluationRun[] }>("/evaluations");
  }

  runEvaluation(strategy: "bm25" | "hybrid") {
    return this.request<EvaluationRun>("/evaluations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ strategy }),
    });
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      let error: ErrorEnvelope["error"] | undefined;
      try {
        const body = (await response.json()) as ErrorEnvelope;
        error = body.error;
      } catch {
        // A proxy or network layer may return a non-JSON body.
      }
      throw new ApiClientError(
        error?.message ?? `请求失败（HTTP ${response.status}）`,
        error?.code ?? "HTTP_ERROR",
        error?.trace_id ?? response.headers.get("x-trace-id") ?? "unknown",
        response.status,
      );
    }
    return (await response.json()) as T;
  }
}

export const dataOSClient = new ApiClient();
