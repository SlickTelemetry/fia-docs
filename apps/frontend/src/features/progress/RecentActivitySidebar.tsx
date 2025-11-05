import { useMemo } from "react";

import type { ProgressEventPayload, ProgressStatus } from "@ai-doc/common";

import { useProgressStore } from "./progressStore";

interface Props {
  batchId: string | null;
  maxEvents?: number;
  className?: string;
}

const STATUS_DOT: Record<ProgressStatus, string> = {
  pending: "bg-slate-600",
  processing: "bg-sky-400",
  retrying: "bg-amber-400",
  completed: "bg-emerald-400",
  failed: "bg-rose-400",
};

export const RecentActivitySidebar = ({ batchId, maxEvents = 30, className }: Props) => {
  const events = useProgressStore((state) =>
    batchId ? state.batches[batchId]?.events ?? [] : []
  );

  const recentEvents = useMemo(() => {
    if (!events.length) return [];
    return events.slice().reverse().slice(0, maxEvents);
  }, [events, maxEvents]);

  return (
    <aside
      className={`flex h-full min-h-0 w-full flex-col rounded-lg border border-slate-800 bg-slate-900/40 p-6 lg:w-72 xl:w-80 ${className ?? ""}`}
    >
      <div>
        <h2 className="text-lg font-semibold">Recent Activity</h2>
        <p className="text-sm text-slate-400">
          Live feed of ingestion, extraction, and schema events for the active batch.
        </p>
      </div>
      <div className="mt-4 flex-1 min-h-0 overflow-y-auto rounded border border-slate-800 bg-slate-950/40">
        {!batchId && (
          <div className="px-3 py-4 text-sm text-slate-500">
            Start a batch to see real-time activity.
          </div>
        )}
        {batchId && recentEvents.length === 0 && (
          <div className="px-3 py-4 text-sm text-slate-500">
            Waiting for updates from the processing pipeline…
          </div>
        )}
        {batchId && recentEvents.length > 0 && (
          <ul className="divide-y divide-slate-800">
            {recentEvents.map((event, index) => (
              <ActivityListItem key={buildKey(event, index)} event={event} />
            ))}
          </ul>
        )}
      </div>
      {batchId && (
        <p className="mt-3 text-xs text-slate-500">Tracking batch: {batchId}</p>
      )}
    </aside>
  );
};

interface ActivityListItemProps {
  event: ProgressEventPayload;
}

const ActivityListItem = ({ event }: ActivityListItemProps) => {
  const timestampLabel = event.timestamp
    ? new Date(event.timestamp).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "—";
  const status: ProgressStatus = event.status ?? "pending";
  const dotColor = STATUS_DOT[status];
  const message = event.message ?? "Stage update received";

  return (
    <li className="px-3 py-2">
      <div className="flex items-center justify-between gap-3 text-xs">
        <div className="flex min-w-0 items-center gap-2 text-slate-300">
          <span className={`h-2 w-2 shrink-0 rounded-full ${dotColor}`} />
          <span className="truncate capitalize">{event.stage.replace(/_/g, " ")}</span>
          <span className="hidden text-slate-500 sm:inline">·</span>
          <span className="truncate text-slate-500">{message}</span>
        </div>
        <span className="shrink-0 text-[11px] text-slate-600">{timestampLabel}</span>
      </div>
      <div className="mt-1 inline-flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
        <span className="capitalize">{status}</span>
        {event.documentId && <span className="truncate">Doc {event.documentId}</span>}
      </div>
    </li>
  );
};

const buildKey = (event: ProgressEventPayload, index: number) =>
  `${event.timestamp ?? "no-ts"}-${event.stage}-${event.status}-${event.documentId ?? "no-doc"}-${index}`;
