import { useEffect, useMemo } from "react";

import type { ProgressEventPayload, ProgressStatus, WorkflowMetrics } from "@ai-doc/common";

import type { UploadItem } from "../uploads/useUploadDocuments";
import { useProgressStore } from "./progressStore";

const STAGES = ["summary", "ingestion", "profiling", "schema_synthesis", "extraction", "consolidation"] as const;

interface Props {
  batchId: string | null;
  uploads: UploadItem[];
  className?: string;
}

interface StageSummary {
  stage: (typeof STAGES)[number];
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
    return STAGES.map((stage) => {
      const stageEvents = events.filter((event) => event.stage === stage);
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
        stage,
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

  const formatStageLabel = (stage: StageSummary["stage"]) => stage.replace("_", " ");

  return (
    <section className={`flex h-full flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900/40 p-6 ${className ?? ""}`}>
        <div className="mt-2">
        <h3 className="text-lg font-semibold">Live Event Stream</h3>
        <div className="mt-2 max-h-64 min-h-[6rem] overflow-y-auto rounded border border-slate-800 bg-slate-950/40">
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
      <div>
        <h2 className="text-lg font-semibold">Processing Timeline</h2>
        <p className="text-sm text-slate-400">
          Track document validation, structural profiling, schema synthesis, and extraction progress.
        </p>
      </div>
      <div className="flex flex-col gap-3">
        {stageProgress.map(({ stage, progress, status, message }) => (
          <div key={stage} className="flex items-center gap-4">
            <span className="w-40 text-sm font-medium capitalize text-slate-300">
              {formatStageLabel(stage)}
            </span>
            <div className="flex-1 h-3 rounded-full bg-slate-800">
              <div
                className={`h-3 rounded-full transition-all ${STATUS_COLOR[status]}`}
                style={{ width: `${status === "pending" ? 3 : Math.max(progress, 8)}%` }}
              />
            </div>
            <div className="flex w-32 flex-col text-right">
              <span className={`text-xs font-medium uppercase ${STATUS_TEXT[status]}`}>
                {STATUS_LABEL[status]}
              </span>
              <span className="text-xs text-slate-500">{Math.round(progress)}%</span>
            </div>
            {/* {message && (
              <span className="max-w-sm truncate text-xs text-slate-500" title={message}>
                {message}
              </span>
            )} */}
          </div>
        ))}
      </div>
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
