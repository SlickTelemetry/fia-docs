import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo } from "react";
import { useProgressStore } from "./progressStore";
const STAGES = ["summary", "ingestion", "profiling", "schema_synthesis", "extraction", "consolidation"];
const STATUS_LABEL = {
    pending: "Pending",
    processing: "In Progress",
    retrying: "Retrying",
    completed: "Completed",
    failed: "Failed"
};
const STATUS_COLOR = {
    pending: "bg-slate-600",
    processing: "bg-sky-500",
    retrying: "bg-amber-400",
    completed: "bg-emerald-500",
    failed: "bg-rose-500"
};
const STATUS_TEXT = {
    pending: "text-slate-500",
    processing: "text-sky-400",
    retrying: "text-amber-400",
    completed: "text-emerald-400",
    failed: "text-rose-400"
};
export const ProgressTimeline = ({ batchId, uploads, className }) => {
    const addEvent = useProgressStore((state) => state.addEvent);
    const resetBatch = useProgressStore((state) => state.resetBatch);
    const events = useProgressStore((state) => batchId ? state.batches[batchId]?.events ?? [] : []);
    useEffect(() => {
        if (batchId) {
            resetBatch(batchId);
        }
    }, [batchId, resetBatch]);
    useEffect(() => {
        if (!batchId)
            return;
        const socketUrl = __API_BASE_URL__
            .replace("https://", "wss://")
            .replace("http://", "ws://")
            .replace(/\/api\/v1$/, "");
        const socket = new WebSocket(`${socketUrl}/ws/jobs/${batchId}`);
        socket.onmessage = (event) => {
            try {
                const payload = JSON.parse(event.data);
                if (batchId) {
                    addEvent(batchId, payload);
                }
            }
            catch (error) {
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
    const stageProgress = useMemo(() => {
        return STAGES.map((stage) => {
            const stageEvents = events.filter((event) => event.stage === stage);
            const last = stageEvents.length ? stageEvents[stageEvents.length - 1] : undefined;
            const status = last?.status ??
                (stageEvents.length ? "processing" : "pending");
            const reportedProgress = typeof last?.progress === "number" ? last.progress : undefined;
            const derivedProgress = status === "completed" || status === "failed"
                ? 100
                : status === "processing" || status === "retrying"
                    ? 45
                    : 0;
            const progress = Math.max(0, Math.min(100, reportedProgress ?? derivedProgress));
            return {
                stage,
                progress,
                status,
                message: last?.message,
            };
        });
    }, [events]);
    const eventStream = useMemo(() => {
        if (!events.length)
            return [];
        return events.slice().reverse().slice(0, 40);
    }, [events]);
    const formatTimestamp = (timestamp) => timestamp
        ? new Date(timestamp).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
        })
        : "—";
    const formatStageLabel = (stage) => stage.replace("_", " ");
    return (_jsxs("section", { className: `flex h-full flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900/40 p-6 ${className ?? ""}`, children: [_jsxs("div", { className: "mt-2", children: [_jsx("h3", { className: "text-lg font-semibold", children: "Live Event Stream" }), _jsx("div", { className: "mt-2 max-h-64 min-h-[6rem] overflow-y-auto rounded border border-slate-800 bg-slate-950/40", children: !eventStream.length ? (_jsx("div", { className: "px-3 py-4 text-xs text-slate-500", children: "Waiting for real-time updates from the processing pipeline\u2026" })) : (_jsx("ul", { className: "divide-y divide-slate-800 text-xs", children: eventStream.map((event, index) => {
                                const status = (event.status ?? "pending");
                                const statusClass = STATUS_TEXT[status];
                                const dotClass = STATUS_COLOR[status];
                                const message = event.message ?? "Stage update received";
                                const progressLabel = typeof event.progress === "number" ? `${Math.round(event.progress)}%` : null;
                                const key = `${event.timestamp ?? "no-ts"}-${event.stage}-${event.status ?? "no-status"}-${index}`;
                                return (_jsxs("li", { className: "px-3 py-2", children: [_jsxs("div", { className: "flex items-center justify-between gap-3", children: [_jsxs("div", { className: "flex min-w-0 items-center gap-2 text-slate-300", children: [_jsx("span", { className: `h-2 w-2 shrink-0 rounded-full ${dotClass}` }), _jsx("span", { className: "truncate capitalize", children: event.stage.replace(/_/g, " ") }), _jsx("span", { className: "hidden text-slate-600 sm:inline", children: "\u00B7" }), _jsx("span", { className: "truncate text-slate-500", children: message })] }), _jsx("span", { className: "shrink-0 text-[11px] text-slate-600", children: formatTimestamp(event.timestamp) })] }), _jsxs("div", { className: "mt-1 inline-flex flex-wrap items-center gap-2 text-[11px] text-slate-500", children: [_jsx("span", { className: `uppercase ${statusClass}`, children: STATUS_LABEL[status] }), progressLabel && _jsx("span", { children: progressLabel }), event.documentId && _jsxs("span", { className: "truncate", children: ["Doc ", event.documentId] })] })] }, key));
                            }) })) })] }), _jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold", children: "Processing Timeline" }), _jsx("p", { className: "text-sm text-slate-400", children: "Track document validation, structural profiling, schema synthesis, and extraction progress." })] }), _jsx("div", { className: "flex flex-col gap-3", children: stageProgress.map(({ stage, progress, status, message }) => (_jsxs("div", { className: "flex items-center gap-4", children: [_jsx("span", { className: "w-40 text-sm font-medium capitalize text-slate-300", children: formatStageLabel(stage) }), _jsx("div", { className: "flex-1 rounded-full bg-slate-800", children: _jsx("div", { className: `h-2 rounded-full transition-all ${STATUS_COLOR[status]}`, style: { width: `${status === "pending" ? 3 : Math.max(progress, 8)}%` } }) }), _jsxs("div", { className: "flex w-32 flex-col text-right", children: [_jsx("span", { className: `text-xs font-medium uppercase ${STATUS_TEXT[status]}`, children: STATUS_LABEL[status] }), _jsxs("span", { className: "text-xs text-slate-500", children: [Math.round(progress), "%"] })] })] }, stage))) }), _jsxs("div", { children: [_jsx("h3", { className: "text-sm font-semibold text-slate-300", children: "Uploads" }), _jsxs("ul", { className: "mt-2 flex flex-col gap-2 text-xs text-slate-400", children: [uploads.map((upload) => (_jsxs("li", { className: "flex items-center justify-between rounded border border-slate-800 bg-slate-900/80 px-3 py-2", children: [_jsx("span", { className: "truncate", children: upload.name }), _jsx("span", { className: "uppercase text-slate-500", children: upload.status })] }, upload.id))), !uploads.length && _jsx("li", { className: "text-slate-600", children: "No uploads yet." })] })] })] }));
};
