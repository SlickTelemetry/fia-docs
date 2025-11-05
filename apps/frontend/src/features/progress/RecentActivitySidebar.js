import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo } from "react";
import { useProgressStore } from "./progressStore";
const STATUS_DOT = {
    pending: "bg-slate-600",
    processing: "bg-sky-400",
    retrying: "bg-amber-400",
    completed: "bg-emerald-400",
    failed: "bg-rose-400",
};
export const RecentActivitySidebar = ({ batchId, maxEvents = 30, className }) => {
    const events = useProgressStore((state) => batchId ? state.batches[batchId]?.events ?? [] : []);
    const recentEvents = useMemo(() => {
        if (!events.length)
            return [];
        return events.slice().reverse().slice(0, maxEvents);
    }, [events, maxEvents]);
    return (_jsxs("aside", { className: `flex h-full min-h-0 w-full flex-col rounded-lg border border-slate-800 bg-slate-900/40 p-6 lg:w-72 xl:w-80 ${className ?? ""}`, children: [_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold", children: "Recent Activity" }), _jsx("p", { className: "text-sm text-slate-400", children: "Live feed of ingestion, extraction, and schema events for the active batch." })] }), _jsxs("div", { className: "mt-4 flex-1 min-h-0 overflow-y-auto rounded border border-slate-800 bg-slate-950/40", children: [!batchId && (_jsx("div", { className: "px-3 py-4 text-sm text-slate-500", children: "Start a batch to see real-time activity." })), batchId && recentEvents.length === 0 && (_jsx("div", { className: "px-3 py-4 text-sm text-slate-500", children: "Waiting for updates from the processing pipeline\u2026" })), batchId && recentEvents.length > 0 && (_jsx("ul", { className: "divide-y divide-slate-800", children: recentEvents.map((event, index) => (_jsx(ActivityListItem, { event: event }, buildKey(event, index)))) }))] }), batchId && (_jsxs("p", { className: "mt-3 text-xs text-slate-500", children: ["Tracking batch: ", batchId] }))] }));
};
const ActivityListItem = ({ event }) => {
    const timestampLabel = event.timestamp
        ? new Date(event.timestamp).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
        })
        : "—";
    const status = event.status ?? "pending";
    const dotColor = STATUS_DOT[status];
    const message = event.message ?? "Stage update received";
    return (_jsxs("li", { className: "px-3 py-2", children: [_jsxs("div", { className: "flex items-center justify-between gap-3 text-xs", children: [_jsxs("div", { className: "flex min-w-0 items-center gap-2 text-slate-300", children: [_jsx("span", { className: `h-2 w-2 shrink-0 rounded-full ${dotColor}` }), _jsx("span", { className: "truncate capitalize", children: event.stage.replace(/_/g, " ") }), _jsx("span", { className: "hidden text-slate-500 sm:inline", children: "\u00B7" }), _jsx("span", { className: "truncate text-slate-500", children: message })] }), _jsx("span", { className: "shrink-0 text-[11px] text-slate-600", children: timestampLabel })] }), _jsxs("div", { className: "mt-1 inline-flex flex-wrap items-center gap-2 text-[11px] text-slate-500", children: [_jsx("span", { className: "capitalize", children: status }), event.documentId && _jsxs("span", { className: "truncate", children: ["Doc ", event.documentId] })] })] }));
};
const buildKey = (event, index) => `${event.timestamp ?? "no-ts"}-${event.stage}-${event.status}-${event.documentId ?? "no-doc"}-${index}`;
