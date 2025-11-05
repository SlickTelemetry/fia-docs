export type ProgressStage =
  | "summary"
  | "ingestion"
  | "profiling"
  | "schema_synthesis"
  | "extraction"
  | "consolidation";

export type ProgressStatus = "pending" | "processing" | "retrying" | "completed" | "failed";

export interface ProgressEventPayload {
  jobId: string;
  stage: ProgressStage;
  progress: number;
  status?: ProgressStatus;
  message?: string;
  timestamp: string;
  documentId?: string;
  payload?: Record<string, unknown>;
}

export const allowedExtensions = [
  ".pdf",
  ".docx",
  ".txt",
  ".html",
  ".md"
] as const;

export type AllowedExtension = (typeof allowedExtensions)[number];

export interface WorkflowMetrics {
  duration_seconds?: number;
  highlights_returned?: number;
  fallback_used?: boolean;
  tables_detected?: number;
  structured_tables?: number;
  normalized_tables?: number;
  artifacts_saved?: Record<string, unknown>;
  excerpt_hash?: string;
  summary_hash?: string;
  text_hash?: string;
  [key: string]: unknown;
}

export interface WorkflowSummaryState {
  summary_text?: string | null;
  highlights?: string[];
  preview?: string | null;
  word_count?: number | null;
  character_count?: number | null;
  metrics?: WorkflowMetrics;
}

export interface WorkflowAnalysisState {
  document_label?: string | null;
  structure?: Record<string, unknown>;
  document_proposals?: Record<string, unknown>[];
  metrics?: WorkflowMetrics;
}

export interface DocumentWorkflowState {
  batch_id: string;
  document_id: string;
  run_id?: string | null;
  status?: string | null;
  current_node?: string | null;
  summary?: WorkflowSummaryState | null;
  analysis?: WorkflowAnalysisState | null;
  created_at?: string | null;
  updated_at?: string | null;
  resumed_at?: string | null;
}
