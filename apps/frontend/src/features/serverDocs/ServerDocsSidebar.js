import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiClient } from "../../services/api";
export const ServerDocsSidebar = ({ batchId, ensureBatch, onBatchResolved, className }) => {
    const [selectedPaths, setSelectedPaths] = useState(new Set());
    const [statusMessage, setStatusMessage] = useState(null);
    const [pollingEnabled, setPollingEnabled] = useState(false);
    const [drawerOpen, setDrawerOpen] = useState(false);
    const { data, isLoading, isError, refetch } = useQuery({
        queryKey: ["server-documents"],
        queryFn: async () => {
            const { data } = await apiClient.get("/storage/server-docs");
            return data;
        },
        refetchInterval: pollingEnabled ? 5000 : false,
    });
    const { mutateAsync: ingestFromServer, isPending: isIngesting } = useMutation({
        mutationFn: async (paths) => {
            const id = await ensureBatch();
            onBatchResolved?.(id);
            await Promise.all(paths.map((path) => apiClient.post(`/batches/${id}/documents/from-server`, { filename: path })));
            return id;
        },
        onSuccess: () => {
            setStatusMessage("Selected documents submitted for ingestion.");
        },
        onError: (error) => {
            const message = error instanceof Error ? error.message : "Unable to ingest document.";
            setStatusMessage(message);
        },
    });
    const treeEntries = useMemo(() => data?.entries ?? [], [data]);
    const selectedCount = selectedPaths.size;
    const handleAnalyzeClick = async () => {
        if (!selectedCount || isIngesting) {
            return;
        }
        setStatusMessage(null);
        await ingestFromServer(Array.from(selectedPaths));
        setSelectedPaths(new Set());
        setDrawerOpen(false);
    };
    return (_jsxs("aside", { className: `flex h-full min-h-0 w-full flex-col rounded-lg border border-slate-800 bg-slate-900/40 p-6 lg:w-72 xl:w-80 ${className ?? ""}`, children: [_jsxs("div", { className: "flex items-center justify-between gap-2", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold", children: "Server Documents" }), _jsx("p", { className: "text-sm text-slate-400", children: "Browse files available on the server." })] }), _jsx("button", { className: "rounded border border-slate-700 p-2 text-slate-300 hover:border-emerald-500 hover:text-emerald-300", onClick: () => refetch(), "aria-label": "Refresh server documents", children: _jsx("svg", { className: "h-3 w-3", viewBox: "0 0 20 20", fill: "currentColor", "aria-hidden": "true", children: _jsx("path", { fillRule: "evenodd", d: "M4 4a7 7 0 019.95-.636.75.75 0 01-1.04 1.08A5.5 5.5 0 105.5 15H7a.75.75 0 010 1.5H5.5A7 7 0 014 4zm11.5 1.5a.75.75 0 011.5 0V11a.75.75 0 01-.75.75H12a.75.75 0 010-1.5h2.19A5.5 5.5 0 116.09 6.556a.75.75 0 01-1.18-.914A7 7 0 1017 11.5V6.5z", clipRule: "evenodd" }) }) })] }), _jsxs("label", { className: "mt-3 flex items-center gap-2 text-xs text-slate-400", children: [_jsx("input", { type: "checkbox", className: "h-3 w-3 rounded border border-slate-600 bg-slate-900", checked: pollingEnabled, onChange: (event) => setPollingEnabled(event.target.checked) }), "Auto-refresh"] }), _jsxs("div", { className: "mt-4 space-y-3 lg:my-4", children: [_jsx("button", { className: "w-full rounded bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400", onClick: handleAnalyzeClick, disabled: !selectedPaths.size || isIngesting, children: isIngesting ? "Queuing…" : "Analyze Selected" }), selectedCount > 0 && (_jsxs("div", { className: "rounded border border-slate-800 bg-slate-950/60 p-2 text-xs text-slate-400", children: [_jsxs("button", { type: "button", onClick: () => setDrawerOpen((prev) => !prev), className: "flex w-full items-center justify-between gap-2 rounded px-1 py-1 text-left text-slate-200 hover:bg-slate-800/40", children: [_jsx("span", { className: "font-semibold", children: "Selected documents" }), _jsxs("span", { className: "flex items-center gap-2 text-[11px] text-slate-400", children: [_jsx("span", { className: "rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-300", children: selectedCount }), _jsx("svg", { className: `h-3 w-3 transition-transform ${drawerOpen ? "" : "-rotate-90"}`, viewBox: "0 0 20 20", fill: "currentColor", "aria-hidden": "true", children: _jsx("path", { fillRule: "evenodd", d: "M5.23 7.21a.75.75 0 011.06.02L10 10.94l3.71-3.71a.75.75 0 011.08 1.04l-4.25 4.25a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z", clipRule: "evenodd" }) })] })] }), drawerOpen && (_jsx("ul", { className: "mt-2 max-h-40 space-y-1 overflow-y-auto pr-2 text-slate-300", children: Array.from(selectedPaths).map((path) => (_jsx("li", { className: "truncate", children: path }, path))) }))] })), statusMessage && _jsx("p", { className: "text-xs text-slate-400", children: statusMessage }), batchId && _jsxs("p", { className: "text-xs text-slate-500", children: ["Active batch: ", batchId] })] }), _jsxs("div", { className: "mt-4 flex-1 min-h-0 overflow-y-auto rounded border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300", children: [isLoading && _jsx("p", { children: "Loading server files\u2026" }), isError && _jsx("p", { className: "text-rose-400", children: "Failed to load server documents." }), !isLoading && !isError && treeEntries.length === 0 && (_jsx("p", { className: "text-slate-500", children: "No files found in the server directory." })), !isLoading && !isError && treeEntries.length > 0 && (_jsx(DocumentTree, { nodes: treeEntries, selectedPaths: selectedPaths, onToggle: (path) => setSelectedPaths((prev) => {
                            const next = new Set(prev);
                            if (next.has(path)) {
                                next.delete(path);
                            }
                            else {
                                next.add(path);
                            }
                            return next;
                        }) }))] })] }));
};
const DocumentTree = ({ nodes, selectedPaths, onToggle, depth = 0 }) => {
    return (_jsx("ul", { className: depth === 0 ? "space-y-1" : "space-y-1 pl-4 border-l border-slate-800", children: nodes.map((node) => (_jsx(DocumentTreeNode, { node: node, selectedPaths: selectedPaths, onToggle: onToggle, depth: depth }, node.path))) }));
};
const DocumentTreeNode = ({ node, selectedPaths, onToggle, depth, }) => {
    const [open, setOpen] = useState(false);
    const isSelected = selectedPaths.has(node.path);
    const formattedDate = node.modified_at ? new Date(node.modified_at).toLocaleString() : undefined;
    if (node.is_dir) {
        return (_jsxs("li", { children: [_jsxs("button", { type: "button", onClick: () => setOpen((prev) => !prev), className: "flex w-full items-center justify-between rounded px-2 py-1 text-left font-medium text-slate-200 hover:bg-slate-800/60", children: [_jsx("span", { className: "truncate", children: node.name }), _jsx("span", { className: "text-xs text-slate-500", children: open ? "−" : "+" })] }), open && node.children && node.children.length > 0 && (_jsx(DocumentTree, { nodes: node.children, selectedPaths: selectedPaths, onToggle: onToggle, depth: depth + 1 })), open && node.children && node.children.length === 0 && (_jsx("p", { className: "pl-4 text-xs text-slate-500", children: "Empty folder" }))] }));
    }
    return (_jsx("li", { children: _jsxs("button", { type: "button", onClick: () => onToggle(node.path), className: `flex w-full flex-col rounded px-2 py-1 text-left ${isSelected ? "border border-emerald-500 bg-emerald-500/10" : "hover:bg-slate-800/60"}`, children: [_jsx("span", { className: "truncate text-slate-200", children: node.name }), _jsxs("span", { className: "text-xs text-slate-500", children: [formatSize(node.size_bytes), formattedDate ? ` · ${formattedDate}` : ""] })] }) }));
};
const formatSize = (size) => {
    if (!size)
        return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let index = 0;
    let value = size;
    while (value >= 1024 && index < units.length - 1) {
        value /= 1024;
        index += 1;
    }
    return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
};
