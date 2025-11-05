import { useCallback, useMemo, useState } from "react";

import type {
  DocumentWorkflowState,
  WorkflowMetrics,
} from "@ai-doc/common";

import type { DocumentAnalysisResponse, DocumentSummaryItem } from "./useBatchDocuments";
import { useBatchDocuments } from "./useBatchDocuments";
import { useWorkflowState } from "./useWorkflowState";
import type { ExtractionAgentOutput } from "./useExtractionResults";
import { useExtractionResults } from "./useExtractionResults";

interface Props {
  batchId: string | null;
  className?: string;
}

const STATUS_LABEL: Record<string, string> = {
  queued: "Queued",
  summarizing: "Summarizing",
  ready_for_analysis: "Ready",
  analysis_queued: "Queued",
  processing: "Processing",
  completed: "Analyzed",
  failed: "Failed"
};

const STATUS_STYLE: Record<string, string> = {
  queued: "border-slate-700 bg-slate-800/50 text-slate-300",
  summarizing: "border-sky-700/60 bg-sky-900/40 text-sky-300",
  ready_for_analysis: "border-emerald-700/60 bg-emerald-900/40 text-emerald-300",
  analysis_queued: "border-amber-700/60 bg-amber-900/40 text-amber-300",
  processing: "border-blue-700/60 bg-blue-900/40 text-blue-300",
  completed: "border-emerald-700/60 bg-emerald-900/40 text-emerald-300",
  failed: "border-rose-700/60 bg-rose-950/50 text-rose-300"
};

const DEFAULT_STATUS_STYLE = "border-slate-700 bg-slate-800/40 text-slate-300";

const formatDuration = (value?: number) =>
  typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(2)}s` : "—";

const formatBoolean = (value?: boolean) => (value ? "Yes" : "No");

const normalizeTableName = (table: Record<string, unknown>, fallback = "Table") => {
  const normalized = table?.normalized as Record<string, unknown> | undefined;
  if (normalized && typeof normalized.table_name === "string" && normalized.table_name.trim()) {
    return normalized.table_name;
  }
  return fallback;
};

const formatBytes = (value?: number | null): string => {
  if (!value || value <= 0) return "—";
  if (value < 1024) {
    return `${value} B`;
  }
  const size = value / 1024;
  if (size < 1024) {
    return `${size.toFixed(1)} KB`;
  }
  const mb = size / 1024;
  if (mb < 1024) {
    return `${mb.toFixed(1)} MB`;
  }
  const gb = mb / 1024;
  return `${gb.toFixed(2)} GB`;
};

const formatDateTime = (value?: string | null): string => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString();
};

const formatConfidence = (value?: number | null): string => {
  if (value === undefined || value === null || Number.isNaN(value)) return "—";
  return `${Math.round(value * 100)}%`;
};

const formatFieldList = (fields: string[] | undefined): string =>
  fields && fields.length ? fields.join(", ") : "—";

const buildActionSummary = (result: DocumentAnalysisResponse | null) => {
  if (!result) return null;
  const parts: string[] = [];
  if (result.queued.length) {
    parts.push(`Queued ${result.queued.length} document${result.queued.length === 1 ? "" : "s"}`);
  }
  if (result.skipped.length) {
    parts.push(`Skipped ${result.skipped.length}`);
  }
  if (result.missing.length) {
    parts.push(`Missing ${result.missing.length}`);
  }
  return parts.join(" · ") || "No documents were queued.";
};

const extractNormalizedTables = (workflow: DocumentWorkflowState | null | undefined) => {
  const structure = workflow?.analysis?.structure as Record<string, unknown> | undefined;
  const tables = structure && (structure as Record<string, unknown>).tables;
  if (!Array.isArray(tables)) {
    return [] as Record<string, unknown>[];
  }
  return tables.filter((table) => Boolean((table as Record<string, unknown>).normalized)) as Record<string, unknown>[];
};

interface WorkflowDetailsProps {
  workflow: DocumentWorkflowState | null | undefined;
  extractionOutputs: ExtractionAgentOutput[];
  isLoading: boolean;
  isExtractionLoading: boolean;
}

const WorkflowDetails = ({
  workflow,
  extractionOutputs,
  isLoading,
  isExtractionLoading,
}: WorkflowDetailsProps) => {
  if (isLoading) {
    return (
      <div className="rounded border border-slate-800 bg-slate-950/40 p-3 text-xs text-slate-400">
        Loading workflow details…
      </div>
    );
  }

  const summaryMetrics = workflow?.summary?.metrics ?? {};
  const analysisMetrics: WorkflowMetrics =
    workflow?.analysis?.metrics ??
    ((workflow?.analysis?.structure as Record<string, unknown> | undefined)?.metrics as WorkflowMetrics | undefined) ??
    {};
  const normalizedTables = extractNormalizedTables(workflow);
  const workflowMissing = !workflow;

  const handleDownloadTable = (table: Record<string, unknown>, index: number) => {
    const normalized = table?.normalized as Record<string, unknown> | undefined;
    if (!normalized) return;
    const blob = new Blob([JSON.stringify(normalized, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const label = normalizeTableName(normalized, `normalized-table-${index + 1}`);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${label.replace(/\s+/g, "-").toLowerCase()}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  const handleDownloadExtraction = (output: ExtractionAgentOutput, index: number) => {
    const payload = output.payload.results;
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const schemaLabel = output.payload.schema.title || output.schema_id || `schema-${index + 1}`;
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${schemaLabel.replace(/\s+/g, "-").toLowerCase()}-extraction.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4 rounded border border-slate-800 bg-slate-950/50 p-4 text-xs text-slate-300">
      {workflowMissing ? (
        <div className="rounded border border-slate-900/60 bg-slate-950/30 p-3 text-[11px] text-slate-500">
          No workflow run has been recorded for this document yet.
        </div>
      ) : null}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Summary metrics</h4>
          <ul className="mt-2 space-y-1 text-slate-400">
            <li>
              <span className="text-slate-500">Duration:</span> {formatDuration(summaryMetrics.duration_seconds as number | undefined)}
            </li>
            <li>
              <span className="text-slate-500">Highlights returned:</span> {String(summaryMetrics.highlights_returned ?? "0")}
            </li>
            <li>
              <span className="text-slate-500">Fallback used:</span> {formatBoolean(Boolean(summaryMetrics.fallback_used))}
            </li>
            {typeof summaryMetrics.excerpt_hash === "string" ? (
              <li>
                <span className="text-slate-500">Excerpt hash:</span> {summaryMetrics.excerpt_hash.slice(0, 12)}
              </li>
            ) : null}
            {typeof summaryMetrics.summary_hash === "string" ? (
              <li>
                <span className="text-slate-500">Summary hash:</span> {summaryMetrics.summary_hash.slice(0, 12)}
              </li>
            ) : null}
          </ul>
        </div>
        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Analysis metrics</h4>
          <ul className="mt-2 space-y-1 text-slate-400">
            <li>
              <span className="text-slate-500">Duration:</span> {formatDuration(analysisMetrics.duration_seconds as number | undefined)}
            </li>
            <li>
              <span className="text-slate-500">Tables detected:</span> {String(analysisMetrics.tables_detected ?? "0")}
            </li>
            <li>
              <span className="text-slate-500">Normalized tables:</span> {String(analysisMetrics.normalized_tables ?? normalizedTables.length)}
            </li>
            {typeof analysisMetrics.text_hash === "string" ? (
              <li>
                <span className="text-slate-500">Text hash:</span> {analysisMetrics.text_hash.slice(0, 12)}
              </li>
            ) : null}
          </ul>
        </div>
      </div>

      {normalizedTables.length ? (
        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Normalized tables</h4>
          <ul className="mt-2 space-y-2">
            {normalizedTables.slice(0, 4).map((table, index) => {
              const normalized = table as Record<string, unknown>;
              const records = Array.isArray((normalized.normalized as Record<string, unknown> | undefined)?.records)
                ? ((normalized.normalized as Record<string, unknown> | undefined)?.records as unknown[]).length
                : 0;
              return (
                <li
                  key={`normalized-${index}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 bg-slate-950/40 p-3"
                >
                  <div className="space-y-1">
                    <div className="text-[11px] font-semibold text-slate-200">
                      {normalizeTableName(normalized, `Normalized table ${index + 1}`)}
                    </div>
                    <div className="text-[11px] text-slate-500">Records: {records}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDownloadTable(normalized, index)}
                    className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:border-slate-500"
                  >
                    Download JSON
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ) : (
        <div className="rounded border border-slate-900/60 bg-slate-950/30 p-3 text-[11px] text-slate-500">
          No normalized tables captured yet.
        </div>
      )}

      <div>
        <h4 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Extraction results</h4>
        {isExtractionLoading ? (
          <div className="mt-2 rounded border border-slate-900/60 bg-slate-950/30 p-3 text-[11px] text-slate-500">
            Loading extraction outputs…
          </div>
        ) : extractionOutputs.length ? (
          <ul className="mt-2 space-y-2">
            {extractionOutputs.map((output, index) => {
              const summary = output.payload.results;
              const schema = output.payload.schema;
              const schemaLabel = schema.title || output.schema_id || `Schema ${index + 1}`;
              const recordCount = summary.records.length;
              const confidence = output.confidence ?? summary.confidence ?? schema.confidence ?? null;
              const sourceTables = summary.source_tables
                ?.map((table) => table.table_name)
                .filter((name): name is string => Boolean(name))
                .join(", ");
              return (
                <li
                  key={`${output.schema_id}-${index}`}
                  className="flex flex-wrap items-start justify-between gap-3 rounded border border-slate-800 bg-slate-950/40 p-3"
                >
                  <div className="space-y-1">
                    <div className="text-[11px] font-semibold text-slate-200">
                      {schemaLabel}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Records: {recordCount} · Confidence: {formatConfidence(confidence)} · Strategy: {summary.strategy}
                    </div>
                    {summary.matched_fields?.length ? (
                      <div className="text-[11px] text-slate-500">
                        Matched: {formatFieldList(summary.matched_fields)}
                      </div>
                    ) : null}
                    {summary.missing_fields?.length ? (
                      <div className="text-[11px] text-slate-500">
                        Missing: {formatFieldList(summary.missing_fields)}
                      </div>
                    ) : null}
                    {sourceTables ? (
                      <div className="text-[11px] text-slate-500">
                        Source tables: {sourceTables}
                      </div>
                    ) : null}
                    {summary.notes ? (
                      <div className="text-[11px] text-slate-400">Notes: {summary.notes}</div>
                    ) : null}
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    {summary.metrics?.coverage !== undefined ? (
                      <span className="text-[10px] uppercase text-slate-500">
                        Coverage {formatConfidence(Number(summary.metrics.coverage))}
                      </span>
                    ) : null}
                    <button
                      type="button"
                      onClick={() => handleDownloadExtraction(output, index)}
                      className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px] text-slate-300 hover:border-slate-500"
                    >
                      Download JSON
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="mt-2 rounded border border-slate-900/60 bg-slate-950/30 p-3 text-[11px] text-slate-500">
            Extraction has not produced outputs for this document yet.
          </div>
        )}
      </div>

      <div className="grid gap-2 text-[11px] text-slate-500 sm:grid-cols-2">
        <div>
          <span className="text-slate-400">Run status:</span> {workflow?.status ?? "—"}
        </div>
        <div>
          <span className="text-slate-400">Current node:</span> {workflow?.current_node ?? "—"}
        </div>
        <div>
          <span className="text-slate-400">Run ID:</span> {workflow?.run_id ?? "—"}
        </div>
        <div>
          <span className="text-slate-400">Last updated:</span> {workflow?.updated_at ? new Date(workflow.updated_at).toLocaleString() : "—"}
        </div>
      </div>
    </div>
  );
};

export const DocumentSummariesPanel = ({ batchId, className }: Props) => {
  const {
    documents,
    readyDocuments,
    isLoading,
    isFetching,
    refetch,
    startAnalysis,
    isStartingAnalysis,
    removeSummary,
    isRemovingSummary
  } = useBatchDocuments(batchId);
  const [lastResult, setLastResult] = useState<DocumentAnalysisResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [removingDocumentId, setRemovingDocumentId] = useState<string | null>(null);
  const {
    data: extractionData,
    isLoading: isExtractionLoading,
    isFetching: isExtractionFetching,
    outputsByDocument,
  } = useExtractionResults(batchId);
  const extractionLoading = (isExtractionLoading && !extractionData) || isExtractionFetching;

  const handleAnalyzeDocument = useCallback(
    async (documentId: string) => {
      if (!batchId) return;
      setErrorMessage(null);
      try {
        const result = await startAnalysis([documentId]);
        setLastResult(result);
      } catch (error) {
        setErrorMessage(
          error instanceof Error ? error.message : "Unable to queue analysis for this document."
        );
      }
    },
    [batchId, startAnalysis]
  );

  const handleRemoveSummary = useCallback(
    async (documentId: string) => {
      if (!batchId) return;
      setErrorMessage(null);
      setRemovingDocumentId(documentId);
      try {
        await removeSummary(documentId);
      } catch (error) {
        setErrorMessage(
          error instanceof Error
            ? error.message
            : "Unable to remove the summary for this document."
        );
      } finally {
        setRemovingDocumentId(null);
      }
    },
    [batchId, removeSummary]
  );

  const handleAnalyzeAll = useCallback(async () => {
    if (!batchId || !readyDocuments.length) return;
    setErrorMessage(null);
    try {
      const result = await startAnalysis();
      setLastResult(result);
    } catch (error) {
      setErrorMessage(
        error instanceof Error
          ? error.message
          : "Unable to queue analysis for the selected documents."
      );
    }
  }, [batchId, readyDocuments.length, startAnalysis]);

  const statusSummary = useMemo(() => buildActionSummary(lastResult), [lastResult]);

  return (
    <section
      className={`flex flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900/40 p-6 ${className ?? ""}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">Document Summaries</h2>
          <p className="text-sm text-slate-400">
            Review each document before kicking off deeper analysis.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void refetch()}
            className="rounded border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-300 hover:border-slate-500 hover:text-slate-200"
          >
            Refresh
          </button>
          <button
            type="button"
            onClick={() => void handleAnalyzeAll()}
            disabled={!batchId || !readyDocuments.length || isStartingAnalysis}
            className={`rounded px-3 py-1 text-xs font-medium transition ${
              !batchId || !readyDocuments.length || isStartingAnalysis
                ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
                : "border-emerald-600 bg-emerald-600/20 text-emerald-200 hover:bg-emerald-500/20"
            }`}
          >
            Analyze All Ready ({readyDocuments.length})
          </button>
        </div>
      </div>

      {!batchId && (
        <div className="rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
          Create a batch and upload documents to receive automated summaries.
        </div>
      )}

      {batchId && isLoading && (
        <div className="rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
          Loading summaries…
        </div>
      )}

      {errorMessage && (
        <div className="rounded border border-rose-800 bg-rose-950/50 p-3 text-xs text-rose-200">
          {errorMessage}
        </div>
      )}

      {statusSummary && (
        <div className="rounded border border-slate-700 bg-slate-900/60 p-3 text-xs text-slate-300">
          <div className="font-medium text-slate-200">Last analysis request</div>
          <div className="mt-1 text-slate-400">{statusSummary}</div>
          {lastResult?.skipped.length ? (
            <ul className="mt-2 space-y-1 text-[11px] text-slate-500">
              {lastResult.skipped.map((item) => (
                <li key={`${item.document_id}-${item.reason}`}>
                  <span className="font-medium text-slate-400">{item.document_id}</span>:{" "}
                  {item.reason}
                </li>
              ))}
            </ul>
          ) : null}
          {lastResult?.missing.length ? (
            <div className="mt-2 text-[11px] text-amber-300">
              Missing: {lastResult.missing.join(", ")}
            </div>
          ) : null}
        </div>
      )}

      {batchId && !isLoading && !documents.length && (
        <div className="rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
          Upload documents to receive instant summaries.
        </div>
      )}

      <ul className="flex flex-col gap-4">
        {documents.map((document) => (
          <DocumentSummaryCard
            key={document.document_id}
            batchId={batchId}
            document={document}
            onAnalyze={handleAnalyzeDocument}
            onRemove={handleRemoveSummary}
            isStartingAnalysis={isStartingAnalysis}
            isRemovingSummary={isRemovingSummary}
            removingDocumentId={removingDocumentId}
            isFetching={isFetching}
            extractionOutputs={outputsByDocument.get(document.document_id) ?? []}
            extractionLoading={extractionLoading}
          />
        ))}
      </ul>
    </section>
  );
};

interface DocumentSummaryCardProps {
  batchId: string | null;
  document: DocumentSummaryItem;
  onAnalyze: (documentId: string) => Promise<void> | void;
  onRemove: (documentId: string) => Promise<void> | void;
  isStartingAnalysis: boolean;
  isRemovingSummary: boolean;
  removingDocumentId: string | null;
  isFetching: boolean;
  extractionOutputs: ExtractionAgentOutput[];
  extractionLoading: boolean;
}

const DocumentSummaryCard = ({
  batchId,
  document,
  onAnalyze,
  onRemove,
  isStartingAnalysis,
  isRemovingSummary,
  removingDocumentId,
  isFetching,
  extractionOutputs,
  extractionLoading,
}: DocumentSummaryCardProps) => {
  const statusClass = STATUS_STYLE[document.status] ?? DEFAULT_STATUS_STYLE;
  const statusLabel = STATUS_LABEL[document.status] ?? document.status;
  const canAnalyze = document.status === "ready_for_analysis";
  const isInFlight = ["analysis_queued", "processing"].includes(document.status);
  const showSummary = Boolean(document.summary && document.summary.trim().length > 0);
  const [showWorkflow, setShowWorkflow] = useState(false);
  const shouldFetchWorkflow = showWorkflow || Boolean(document.summary);
  const { data: workflowState, isLoading: isWorkflowLoading } = useWorkflowState(
    batchId,
    document.document_id,
    shouldFetchWorkflow,
  );

  const summaryFallbackUsed = workflowState?.summary?.metrics?.fallback_used;
  const summaryMetrics = workflowState?.summary?.metrics ?? {};

  return (
    <li className="rounded-lg border border-slate-800 bg-slate-950/40 p-5 shadow-sm shadow-slate-950/40">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">{document.filename}</h3>
          <div className="mt-1 flex flex-wrap gap-3 text-[11px] text-slate-500">
            <span>Uploaded {formatDateTime(document.created_at)}</span>
            {document.word_count ? <span>Words: {document.word_count}</span> : null}
            {document.size_bytes ? <span>Size: {formatBytes(document.size_bytes)}</span> : null}
          </div>
        </div>
        <span className={`rounded-full border px-3 py-1 text-[11px] uppercase tracking-wide ${statusClass}`}>
          {statusLabel}
          {isFetching && document.status === "summarizing" ? "…" : ""}
        </span>
      </div>

      <div className="mt-3 text-sm leading-relaxed text-slate-300">
        {showSummary ? document.summary : "Summary pending…"}
      </div>

      {summaryFallbackUsed ? (
        <div className="mt-2 inline-flex items-center gap-2 rounded-full border border-amber-600/60 bg-amber-900/30 px-2 py-1 text-[11px] text-amber-200">
          <span className="font-semibold text-amber-100">Fallback summary</span>
          <span className="text-amber-200/80">The rule-based backup summarizer was used.</span>
        </div>
      ) : null}

      {document.summary_highlights?.length ? (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-400">
          {document.summary_highlights.map((highlight, index) => (
            <li key={`${document.document_id}-highlight-${index}`}>{highlight}</li>
          ))}
        </ul>
      ) : null}

      const summaryMetrics = workflowState?.summary?.metrics ?? {};

      <div className="mt-4 flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
        <span>Last updated {formatDateTime(document.updated_at)}</span>
        {document.summary_generated_at ? (
          <span>Summary ready {formatDateTime(document.summary_generated_at)}</span>
        ) : null}
        <span>Document ID: {document.document_id}</span>
        {typeof summaryMetrics.summary_hash === "string" ? (
          <span>Summary hash: {summaryMetrics.summary_hash.slice(0, 12)}</span>
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => void onAnalyze(document.document_id)}
          disabled={!canAnalyze || isStartingAnalysis}
          className={`rounded px-3 py-1 text-sm transition ${
            !canAnalyze || isStartingAnalysis
              ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
              : "border-emerald-600 bg-emerald-600/20 text-emerald-200 hover:bg-emerald-600/30"
          }`}
        >
          {isInFlight ? "Queued…" : "Analyze document"}
        </button>
        <button
          type="button"
          onClick={() => void onRemove(document.document_id)}
          disabled={!document.summary || removingDocumentId === document.document_id || isRemovingSummary}
          className={`rounded px-3 py-1 text-sm transition ${
            !document.summary
              ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
              : "border-slate-700 bg-slate-900/60 text-slate-400 hover:border-rose-600 hover:text-rose-300"
          }`}
        >
          {removingDocumentId === document.document_id ? "Removing…" : "Remove summary"}
        </button>
        <button
          type="button"
          onClick={() => setShowWorkflow((previous) => !previous)}
          className="rounded border border-slate-700 bg-slate-900 px-3 py-1 text-sm text-slate-300 hover:border-slate-500"
        >
          {showWorkflow ? "Hide workflow details" : "View workflow details"}
        </button>
        {isInFlight ? (
          <span className="text-xs text-slate-500">
            Analysis queued — check the progress stream for updates.
          </span>
        ) : null}
      </div>

      {showWorkflow ? (
        <div className="mt-4">
          <WorkflowDetails
            workflow={workflowState}
            extractionOutputs={extractionOutputs}
            isLoading={isWorkflowLoading}
            isExtractionLoading={extractionLoading}
          />
        </div>
      ) : null}
    </li>
  );
};
