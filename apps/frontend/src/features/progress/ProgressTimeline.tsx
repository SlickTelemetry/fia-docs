import { useEffect, useMemo } from "react";

import type { ProgressEventPayload, ProgressStatus, WorkflowMetrics } from "@ai-doc/common";

import type { UploadItem } from "../uploads/useUploadDocuments";
import { useProgressStore } from "./progressStore";

interface StageInfo {
  key: string;
  label: string;
  description: string;
  phase: number;
  trigger: string;
}

const PIPELINE_STAGES: StageInfo[] = [
  {
    key: "summary",
    label: "Summary",
    description: "Generates document summary and highlights",
    phase: 1,
    trigger: "Document added",
  },
  {
    key: "ingestion",
    label: "Ingestion",
    description: "Validates and prepares document for analysis",
    phase: 2,
    trigger: "Analyze clicked",
  },
  {
    key: "profiling",
    label: "Profiling",
    description: "Derives structure, runs analysis agents",
    phase: 2,
    trigger: "After ingestion",
  },
  {
    key: "schema_synthesis",
    label: "Schema Synthesis",
    description: "Generates unified schema proposals",
    phase: 3,
    trigger: "Auto after analysis",
  },
  {
    key: "extraction",
    label: "Extraction",
    description: "Extracts data using selected schemas",
    phase: 4,
    trigger: "Extract clicked",
  },
];

const PHASE_INFO: Record<number, { name: string; color: string }> = {
  1: { name: "Ingestion & Summary", color: "bg-violet-500/20 border-violet-500/50" },
  2: { name: "Analysis", color: "bg-sky-500/20 border-sky-500/50" },
  3: { name: "Schema Synthesis", color: "bg-amber-500/20 border-amber-500/50" },
  4: { name: "Extraction", color: "bg-emerald-500/20 border-emerald-500/50" },
};

interface Props {
  batchId: string | null;
  uploads: UploadItem[];
  className?: string;
}

interface StageSummary {
  stage: StageInfo;
  progress: number;
  status: ProgressStatus;
  message?: string;
}

const STATUS_LABEL: Record<ProgressStatus, string> = {
  pending: "Pending",
  processing: "In Progress",
  retrying: "Retrying",
  completed: "Completed",
  failed: "Failed"
};

const STATUS_COLOR: Record<ProgressStatus, string> = {
  pending: "bg-slate-600",
  processing: "bg-sky-500",
  retrying: "bg-amber-400",
  completed: "bg-emerald-500",
  failed: "bg-rose-500"
};

const STATUS_TEXT: Record<ProgressStatus, string> = {
  pending: "text-slate-500",
  processing: "text-sky-400",
  retrying: "text-amber-400",
  completed: "text-emerald-400",
  failed: "text-rose-400"
};

const toPercent = (value?: number): number | undefined => {
  if (typeof value !== "number" || Number.isNaN(value)) return undefined;
  const percent = value <= 1 ? value * 100 : value;
  return Math.max(0, Math.min(100, percent));
};

const summarizeMetrics = (payload?: Record<string, unknown>): string | null => {
  if (!payload) return null;
  const metrics = (payload.metrics as WorkflowMetrics | undefined) ??
    (payload.analysisMetrics as WorkflowMetrics | undefined);
  if (!metrics) return null;

  const parts: string[] = [];
  if (typeof metrics.duration_seconds === "number") {
    parts.push(`t=${metrics.duration_seconds.toFixed(2)}s`);
  }
  if (typeof metrics.highlights_returned === "number") {
    parts.push(`highlights=${metrics.highlights_returned}`);
  }
  if (typeof metrics.tables_detected === "number") {
    parts.push(`tables=${metrics.tables_detected}`);
  }
  if (typeof metrics.normalized_tables === "number") {
    parts.push(`normalized=${metrics.normalized_tables}`);
  }
  if (typeof metrics.fallback_used === "boolean") {
    parts.push(metrics.fallback_used ? "fallback" : "primary");
  }
  if (typeof metrics.excerpt_hash === "string") {
    parts.push(`excerpt#=${metrics.excerpt_hash.slice(0, 8)}`);
  }
  if (typeof metrics.summary_hash === "string") {
    parts.push(`summary#=${metrics.summary_hash.slice(0, 8)}`);
  }
  if (typeof metrics.text_hash === "string") {
    parts.push(`text#=${metrics.text_hash.slice(0, 8)}`);
  }
  if (!parts.length) return null;
  return parts.join(" • ");
};

export const ProgressTimeline = ({ batchId, uploads, className }: Props) => {
  const addEvent = useProgressStore((state) => state.addEvent);
  const resetBatch = useProgressStore((state) => state.resetBatch);
  const events = useProgressStore((state) =>
    batchId ? state.batches[batchId]?.events ?? [] : []
  );

  useEffect(() => {
    if (batchId) {
      resetBatch(batchId);
    }
  }, [batchId, resetBatch]);

  useEffect(() => {
    if (!batchId) return;

    const socketUrl = __API_BASE_URL__
      .replace("https://", "wss://")
      .replace("http://", "ws://")
      .replace(/\/api\/v1$/, "");

    const socket = new WebSocket(`${socketUrl}/ws/jobs/${batchId}`);

    socket.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data) as ProgressEventPayload;
        if (batchId) {
          addEvent(batchId, payload);
        }
      } catch (error) {
        console.error("Failed to parse progress event", error);
      }
    };

    socket.onerror = (error) => {
      console.error("Progress socket error", error);
    };

    return () => {
      socket.close();
    };
  }, [batchId, addEvent]);

  const stageProgress: StageSummary[] = useMemo(() => {
    return PIPELINE_STAGES.map((stageInfo) => {
      const stageEvents = events.filter((event) => event.stage === stageInfo.key);
      const last = stageEvents.length ? stageEvents[stageEvents.length - 1] : undefined;
      const status =
        (last?.status as ProgressStatus | undefined) ??
        (stageEvents.length ? "processing" : "pending");
      const reportedProgress = toPercent(last?.progress);
      const derivedProgress =
        status === "completed" || status === "failed"
          ? 100
          : status === "processing" || status === "retrying"
          ? 45
          : 0;
      const progress = Math.max(
        0,
        Math.min(100, reportedProgress ?? derivedProgress)
      );
      return {
        stage: stageInfo,
        progress,
        status,
        message: last?.message,
      };
    });
  }, [events]);

  const eventStream = useMemo(() => {
    if (!events.length) return [];
    return events.slice().reverse().slice(0, 40);
  }, [events]);

  const formatTimestamp = (timestamp?: string) =>
    timestamp
      ? new Date(timestamp).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      : "—";

  // Group stages by phase for rendering
  const stagesByPhase = useMemo(() => {
    const grouped: Record<number, StageSummary[]> = {};
    for (const summary of stageProgress) {
      const phase = summary.stage.phase;
      if (!grouped[phase]) grouped[phase] = [];
      grouped[phase].push(summary);
    }
    return grouped;
  }, [stageProgress]);

  return (
    <section className={`flex h-full flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900/40 p-6 ${className ?? ""}`}>
      <div>
        <h2 className="text-lg font-semibold">Processing Timeline</h2>
        <p className="text-sm text-slate-400">
          Track document processing through each phase of the pipeline.
        </p>
      </div>

      <div className="flex flex-col gap-2">
        {Object.entries(stagesByPhase).map(([phaseNum, stages]) => {
          const phase = Number(phaseNum);
          const phaseInfo = PHASE_INFO[phase];
          return (
            <div key={phase}>
              {/* Phase Header */}
              <div className={`mb-2 rounded border px-3 py-2 ${phaseInfo.color}`}>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-slate-300">Phase {phase}</span>
                  <span className="text-sm font-semibold">{phaseInfo.name}</span>
                </div>
              </div>

              {/* Stage Cards */}
              {stages.map(({ stage, progress, status, message }) => (
                <div
                  key={stage.key}
                  className="mb-2 rounded-lg border border-slate-800 bg-slate-950/40 p-3"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-200">
                          {stage.label}
                        </span>
                        <span className="text-xs text-slate-500">
                          ({stage.trigger})
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-0.5">
                        {stage.description}
                      </p>
                    </div>
                    <span className="text-xs text-slate-300 shrink-0">
                      {Math.round(progress)}%
                    </span>
                  </div>

                  {/* Progress Bar */}
                  <div className="mt-2 h-2 rounded-full bg-slate-800">
                    <div
                      className={`h-2 rounded-full transition-all ${STATUS_COLOR[status]}`}
                      style={{ width: `${status === "pending" ? 3 : Math.max(progress, 8)}%` }}
                    />
                  </div>

                  {/* Status and Message */}
                  <div className="mt-1 flex items-center justify-between">
                    <span className={`text-xs font-medium uppercase ${STATUS_TEXT[status]}`}>
                      {STATUS_LABEL[status]}
                    </span>
                    {message && (
                      <span className="text-xs text-slate-500 truncate max-w-[200px]" title={message}>
                        {message}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          );
        })}
      </div>

      {/* Live Event Stream */}
      <div className="mt-2">
        <h3 className="text-sm font-semibold text-slate-300">Live Event Stream</h3>
        <div className="mt-2 max-h-48 min-h-[4rem] overflow-y-auto rounded border border-slate-800 bg-slate-950/40">
          {!eventStream.length ? (
            <div className="px-3 py-4 text-xs text-slate-500">
              Waiting for real-time updates from the processing pipeline…
            </div>
          ) : (
            <ul className="divide-y divide-slate-800 text-xs">
              {eventStream.map((event, index) => {
                const status = (event.status ?? "pending") as ProgressStatus;
                const statusClass = STATUS_TEXT[status];
                const dotClass = STATUS_COLOR[status];
                const message = event.message ?? "Stage update received";
                const progressValue = toPercent(event.progress);
                const progressLabel =
                  typeof progressValue === "number" ? `${Math.round(progressValue)}%` : null;
                const metricsLabel = summarizeMetrics(event.payload as Record<string, unknown> | undefined);
                const key = `${event.timestamp ?? "no-ts"}-${event.stage}-${event.status ?? "no-status"}-${index}`;
                return (
                  <li key={key} className="px-3 py-2">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex min-w-0 items-center gap-2 text-slate-300">
                        <span className={`h-2 w-2 shrink-0 rounded-full ${dotClass}`} />
                        <span className="truncate capitalize">{event.stage.replace(/_/g, " ")}</span>
                        <span className="hidden text-slate-600 sm:inline">·</span>
                        <span className="truncate text-slate-500">{message}</span>
                      </div>
                      <span className="shrink-0 text-[11px] text-slate-600">
                        {formatTimestamp(event.timestamp)}
                      </span>
                    </div>
                    <div className="mt-1 inline-flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      <span className={`uppercase ${statusClass}`}>{STATUS_LABEL[status]}</span>
                      {progressLabel && <span>{progressLabel}</span>}
                      {event.documentId && <span className="truncate">Doc {event.documentId}</span>}
                      {metricsLabel ? <span className="truncate text-slate-400">{metricsLabel}</span> : null}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>

      {/* Uploads */}
      <div>
        <h3 className="text-sm font-semibold text-slate-300">Uploads</h3>
        <ul className="mt-2 flex flex-col gap-2 text-xs text-slate-400">
          {uploads.map((upload) => (
            <li
              key={upload.id}
              className="flex items-center justify-between rounded border border-slate-800 bg-slate-900/80 px-3 py-2"
            >
              <span className="truncate">{upload.name}</span>
              <span className="uppercase text-slate-500">{upload.status}</span>
            </li>
          ))}
          {!uploads.length && <li className="text-slate-600">No uploads yet.</li>}
        </ul>
      </div>
    </section>
  );
};
