import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useCallback, useMemo, useState } from "react";
import { useBatchDocuments } from "./useBatchDocuments";
const STATUS_LABEL = {
    queued: "Queued",
    summarizing: "Summarizing",
    ready_for_analysis: "Ready",
    analysis_queued: "Queued",
    processing: "Processing",
    completed: "Analyzed",
    failed: "Failed"
};
const STATUS_STYLE = {
    queued: "border-slate-700 bg-slate-800/50 text-slate-300",
    summarizing: "border-sky-700/60 bg-sky-900/40 text-sky-300",
    ready_for_analysis: "border-emerald-700/60 bg-emerald-900/40 text-emerald-300",
    analysis_queued: "border-amber-700/60 bg-amber-900/40 text-amber-300",
    processing: "border-blue-700/60 bg-blue-900/40 text-blue-300",
    completed: "border-emerald-700/60 bg-emerald-900/40 text-emerald-300",
    failed: "border-rose-700/60 bg-rose-950/50 text-rose-300"
};
const DEFAULT_STATUS_STYLE = "border-slate-700 bg-slate-800/40 text-slate-300";
const formatBytes = (value) => {
    if (!value || value <= 0)
        return "—";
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
const formatDateTime = (value) => {
    if (!value)
        return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
        return value;
    }
    return date.toLocaleString();
};
const buildActionSummary = (result) => {
    if (!result)
        return null;
    const parts = [];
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
export const DocumentSummariesPanel = ({ batchId, className }) => {
    const { documents, readyDocuments, isLoading, isFetching, refetch, startAnalysis, isStartingAnalysis, removeSummary, isRemovingSummary } = useBatchDocuments(batchId);
    const [lastResult, setLastResult] = useState(null);
    const [errorMessage, setErrorMessage] = useState(null);
    const [removingDocumentId, setRemovingDocumentId] = useState(null);
    const handleAnalyzeDocument = useCallback(async (documentId) => {
        if (!batchId)
            return;
        setErrorMessage(null);
        try {
            const result = await startAnalysis([documentId]);
            setLastResult(result);
        }
        catch (error) {
            setErrorMessage(error instanceof Error ? error.message : "Unable to queue analysis for this document.");
        }
    }, [batchId, startAnalysis]);
    const handleRemoveSummary = useCallback(async (documentId) => {
        if (!batchId)
            return;
        setErrorMessage(null);
        setRemovingDocumentId(documentId);
        try {
            await removeSummary(documentId);
        }
        catch (error) {
            setErrorMessage(error instanceof Error
                ? error.message
                : "Unable to remove the summary for this document.");
        }
        finally {
            setRemovingDocumentId(null);
        }
    }, [batchId, removeSummary]);
    const handleAnalyzeAll = useCallback(async () => {
        if (!batchId || !readyDocuments.length)
            return;
        setErrorMessage(null);
        try {
            const result = await startAnalysis();
            setLastResult(result);
        }
        catch (error) {
            setErrorMessage(error instanceof Error
                ? error.message
                : "Unable to queue analysis for the selected documents.");
        }
    }, [batchId, readyDocuments.length, startAnalysis]);
    const statusSummary = useMemo(() => buildActionSummary(lastResult), [lastResult]);
    return (_jsxs("section", { className: `flex flex-col gap-4 rounded-lg border border-slate-800 bg-slate-900/40 p-6 ${className ?? ""}`, children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-3", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold text-slate-100", children: "Document Summaries" }), _jsx("p", { className: "text-sm text-slate-400", children: "Review each document before kicking off deeper analysis." })] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsx("button", { type: "button", onClick: () => void refetch(), className: "rounded border border-slate-700 bg-slate-800 px-3 py-1 text-xs text-slate-300 hover:border-slate-500 hover:text-slate-200", children: "Refresh" }), _jsxs("button", { type: "button", onClick: () => void handleAnalyzeAll(), disabled: !batchId || !readyDocuments.length || isStartingAnalysis, className: `rounded px-3 py-1 text-xs font-medium transition ${!batchId || !readyDocuments.length || isStartingAnalysis
                                    ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
                                    : "border-emerald-600 bg-emerald-600/20 text-emerald-200 hover:bg-emerald-500/20"}`, children: ["Analyze All Ready (", readyDocuments.length, ")"] })] })] }), !batchId && (_jsx("div", { className: "rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400", children: "Create a batch and upload documents to receive automated summaries." })), batchId && isLoading && (_jsx("div", { className: "rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400", children: "Loading summaries\u2026" })), errorMessage && (_jsx("div", { className: "rounded border border-rose-800 bg-rose-950/50 p-3 text-xs text-rose-200", children: errorMessage })), statusSummary && (_jsxs("div", { className: "rounded border border-slate-700 bg-slate-900/60 p-3 text-xs text-slate-300", children: [_jsx("div", { className: "font-medium text-slate-200", children: "Last analysis request" }), _jsx("div", { className: "mt-1 text-slate-400", children: statusSummary }), lastResult?.skipped.length ? (_jsx("ul", { className: "mt-2 space-y-1 text-[11px] text-slate-500", children: lastResult.skipped.map((item) => (_jsxs("li", { children: [_jsx("span", { className: "font-medium text-slate-400", children: item.document_id }), ":", " ", item.reason] }, `${item.document_id}-${item.reason}`))) })) : null, lastResult?.missing.length ? (_jsxs("div", { className: "mt-2 text-[11px] text-amber-300", children: ["Missing: ", lastResult.missing.join(", ")] })) : null] })), batchId && !isLoading && !documents.length && (_jsx("div", { className: "rounded border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400", children: "Upload documents to receive instant summaries." })), _jsx("ul", { className: "flex flex-col gap-4", children: documents.map((document) => {
                    const statusClass = STATUS_STYLE[document.status] ?? DEFAULT_STATUS_STYLE;
                    const statusLabel = STATUS_LABEL[document.status] ?? document.status;
                    const canAnalyze = document.status === "ready_for_analysis";
                    const isInFlight = ["analysis_queued", "processing"].includes(document.status);
                    const showSummary = document.summary && document.summary.trim().length > 0;
                    return (_jsxs("li", { className: "rounded-lg border border-slate-800 bg-slate-950/40 p-5 shadow-sm shadow-slate-950/40", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-3", children: [_jsxs("div", { children: [_jsx("h3", { className: "text-sm font-semibold text-slate-100", children: document.filename }), _jsxs("div", { className: "mt-1 flex flex-wrap gap-3 text-[11px] text-slate-500", children: [_jsxs("span", { children: ["Uploaded ", formatDateTime(document.created_at)] }), document.word_count ? _jsxs("span", { children: ["Words: ", document.word_count] }) : null, document.size_bytes ? _jsxs("span", { children: ["Size: ", formatBytes(document.size_bytes)] }) : null] })] }), _jsxs("span", { className: `rounded-full border px-3 py-1 text-[11px] uppercase tracking-wide ${statusClass}`, children: [statusLabel, isFetching && document.status === "summarizing" ? "…" : ""] })] }), _jsx("div", { className: "mt-3 text-sm leading-relaxed text-slate-300", children: showSummary ? document.summary : "Summary pending…" }), document.summary_highlights?.length ? (_jsx("ul", { className: "mt-3 list-disc space-y-1 pl-5 text-xs text-slate-400", children: document.summary_highlights.map((highlight, index) => (_jsx("li", { children: highlight }, `${document.document_id}-highlight-${index}`))) })) : null, _jsxs("div", { className: "mt-4 flex flex-wrap items-center gap-3 text-[11px] text-slate-500", children: [_jsxs("span", { children: ["Last updated ", formatDateTime(document.updated_at)] }), document.summary_generated_at ? (_jsxs("span", { children: ["Summary ready ", formatDateTime(document.summary_generated_at)] })) : null, _jsxs("span", { children: ["Document ID: ", document.document_id] })] }), _jsxs("div", { className: "mt-4 flex flex-wrap gap-2", children: [_jsx("button", { type: "button", onClick: () => void handleAnalyzeDocument(document.document_id), disabled: !canAnalyze || isStartingAnalysis, className: `rounded px-3 py-1 text-sm transition ${!canAnalyze || isStartingAnalysis
                                            ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
                                            : "border-emerald-600 bg-emerald-600/20 text-emerald-200 hover:bg-emerald-600/30"}`, children: isInFlight ? "Queued…" : "Analyze document" }), _jsx("button", { type: "button", onClick: () => void handleRemoveSummary(document.document_id), disabled: !document.summary ||
                                            removingDocumentId === document.document_id ||
                                            isRemovingSummary, className: `rounded px-3 py-1 text-sm transition ${!document.summary
                                            ? "cursor-not-allowed border-slate-700 bg-slate-800 text-slate-500"
                                            : "border-slate-700 bg-slate-900/60 text-slate-400 hover:border-rose-600 hover:text-rose-300"}`, children: removingDocumentId === document.document_id ? "Removing…" : "Remove summary" }), isInFlight ? (_jsx("span", { className: "text-xs text-slate-500", children: "Analysis queued \u2014 check the progress stream for updates." })) : null] })] }, document.document_id));
                }) })] }));
};
