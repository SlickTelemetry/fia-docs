import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiClient } from "../../services/api";
import { selectStageSnapshot, useProgressStore } from "../progress/progressStore";
const schemaQueryKey = (batchId) => ["schema-proposals", batchId];
const stringifyValue = (value) => {
    if (value === null)
        return "null";
    if (typeof value === "string")
        return value;
    if (typeof value === "number" || typeof value === "boolean")
        return String(value);
    try {
        return JSON.stringify(value, null, 2);
    }
    catch {
        return String(value);
    }
};
export const SchemaPanel = ({ batchId }) => {
    const [selected, setSelected] = useState([]);
    const [viewMode, setViewMode] = useState("cards");
    const [scope, setScope] = useState("documents");
    const schemaStage = selectStageSnapshot(batchId, "schema_synthesis");
    const { data, isLoading, refetch } = useQuery({
        queryKey: schemaQueryKey(batchId),
        enabled: Boolean(batchId),
        queryFn: async () => {
            const { data } = await apiClient.get(`/batches/${batchId}/schemas`);
            return data;
        },
        refetchOnWindowFocus: false,
        staleTime: 0,
    });
    const { mutate: submitSelection, isPending } = useMutation({
        mutationFn: async () => {
            if (!batchId)
                return null;
            const { data } = await apiClient.post(`/batches/${batchId}/schemas/select`, {
                schema_ids: selected,
            });
            return data;
        },
    });
    const variants = useMemo(() => data?.variants ?? [], [data]);
    const schemaStatus = schemaStage?.status;
    const isGenerating = schemaStatus === "processing" || schemaStatus === "retrying";
    const isFailed = schemaStatus === "failed";
    const statusRef = useRef(schemaStatus);
    const documentSchemaEventCount = useProgressStore((state) => {
        if (!batchId)
            return 0;
        const events = state.batches[batchId]?.events ?? [];
        return events.filter((event) => event.stage === "schema_synthesis" && event.payload?.scope === "document").length;
    });
    const documentEventRef = useRef(documentSchemaEventCount);
    useEffect(() => {
        if (!batchId) {
            return;
        }
        const previous = statusRef.current;
        statusRef.current = schemaStatus;
        const shouldRefetch = (schemaStatus === "completed" || schemaStatus === "retrying") && schemaStatus !== previous;
        if (shouldRefetch) {
            void refetch();
        }
    }, [batchId, schemaStatus, refetch]);
    useEffect(() => {
        if (!batchId) {
            return;
        }
        if (documentSchemaEventCount !== documentEventRef.current) {
            documentEventRef.current = documentSchemaEventCount;
            void refetch();
        }
    }, [batchId, documentSchemaEventCount, refetch]);
    useEffect(() => {
        setSelected((prev) => prev.filter((id) => variants.some((variant) => variant.schema_id === id)));
    }, [variants]);
    const { documentGroups, unifiedVariants } = useMemo(() => {
        const perDocument = new Map();
        const unified = [];
        for (const variant of variants) {
            if (variant.document_id) {
                const entry = perDocument.get(variant.document_id) ?? {
                    documentId: variant.document_id,
                    label: variant.document_label ?? `Document ${variant.document_id.slice(0, 6).toUpperCase()}`,
                    variants: [],
                };
                if (!entry.label && variant.document_label) {
                    entry.label = variant.document_label;
                }
                entry.variants.push(variant);
                perDocument.set(variant.document_id, entry);
            }
            else {
                unified.push(variant);
            }
        }
        const groups = Array.from(perDocument.values());
        groups.sort((a, b) => a.label.localeCompare(b.label));
        return { documentGroups: groups, unifiedVariants: unified };
    }, [variants]);
    const hasDocumentSchemas = documentGroups.length > 0;
    const hasUnifiedSchemas = unifiedVariants.length > 0;
    useEffect(() => {
        if (scope === "documents" && !hasDocumentSchemas && hasUnifiedSchemas) {
            setScope("unified");
        }
        else if (scope === "unified" && !hasUnifiedSchemas && hasDocumentSchemas) {
            setScope("documents");
        }
    }, [scope, hasDocumentSchemas, hasUnifiedSchemas]);
    const toggleSelection = useCallback((schemaId) => {
        setSelected((prev) => prev.includes(schemaId) ? prev.filter((id) => id !== schemaId) : [...prev, schemaId]);
    }, []);
    const renderCardVariant = useCallback((variant) => {
        const isActive = selected.includes(variant.schema_id);
        return (_jsxs("article", { className: `cursor-pointer rounded border p-4 transition hover:border-emerald-500 ${isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/80"}`, onClick: () => toggleSelection(variant.schema_id), children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsx("h3", { className: "text-base font-semibold text-slate-100", children: variant.title }), _jsxs("span", { className: "text-xs text-slate-400", children: [Math.round(variant.confidence * 100), "% confidence"] })] }), _jsxs("ul", { className: "mt-3 space-y-2 text-xs text-slate-400", children: [variant.fields.map((field) => {
                            const badges = [];
                            if (field.required)
                                badges.push("Required");
                            if (field.nullable)
                                badges.push("Nullable");
                            if (field.format)
                                badges.push(`Format: ${field.format}`);
                            if (field.unit)
                                badges.push(`Unit: ${field.unit}`);
                            const sampleValue = field.sample_value;
                            const sampleText = sampleValue === undefined ? "" : stringifyValue(sampleValue);
                            const isComplexSample = sampleValue !== undefined && sampleValue !== null && typeof sampleValue === "object";
                            const enumValues = Array.isArray(field.enum_values) ? field.enum_values : undefined;
                            return (_jsxs("li", { className: "rounded border border-slate-800 bg-slate-950/40 px-3 py-2", children: [_jsxs("div", { className: "flex items-center justify-between gap-2", children: [_jsx("span", { className: "font-medium text-slate-200", children: field.title ?? field.name }), _jsx("span", { className: "text-[10px] uppercase tracking-wide text-slate-500", children: field.type })] }), (field.category || field.description) && (_jsxs("div", { className: "mt-1 flex flex-wrap items-center gap-2 text-[11px] leading-snug text-slate-400", children: [field.category && (_jsx("span", { className: "rounded-full bg-slate-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-300", children: field.category })), field.description && _jsx("span", { children: field.description })] })), badges.length > 0 && (_jsx("div", { className: "mt-2 flex flex-wrap gap-2 text-[11px]", children: badges.map((badge) => (_jsx("span", { className: "rounded-full border border-slate-700 bg-slate-900/70 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-200", children: badge }, badge))) })), field.source_section && (_jsxs("p", { className: "mt-2 text-[11px] text-slate-500", children: ["Source: ", _jsx("span", { className: "text-slate-300", children: field.source_section })] })), field.regex && (_jsxs("p", { className: "mt-2 text-[11px] text-slate-500", children: ["Regex: ", _jsx("code", { className: "text-slate-200", children: field.regex })] })), enumValues && enumValues.length > 0 && (_jsxs("div", { className: "mt-2 text-[11px] text-slate-400", children: [_jsx("span", { className: "font-semibold uppercase tracking-wide text-slate-500", children: "Enum Values:" }), _jsx("div", { className: "mt-1 flex flex-wrap gap-2", children: enumValues.map((value, index) => (_jsx("code", { className: "rounded bg-slate-900 px-2 py-0.5 text-xs text-emerald-200", children: stringifyValue(value) }, index))) })] })), sampleValue !== undefined && sampleValue !== null && sampleText && (_jsxs("div", { className: "mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300", children: [_jsx("span", { className: "mr-2 font-semibold uppercase tracking-wide text-slate-500", children: "Sample" }), isComplexSample ? (_jsx("pre", { className: "mt-1 whitespace-pre-wrap break-words text-xs text-emerald-200", children: sampleText })) : (_jsx("span", { className: "font-mono text-xs text-emerald-200", children: sampleText }))] })), field.items && (_jsxs("div", { className: "mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300", children: [_jsx("span", { className: "font-semibold uppercase tracking-wide text-slate-500", children: "Array Items" }), _jsx("pre", { className: "mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-xs text-emerald-200", children: JSON.stringify(field.items, null, 2) })] })), field.properties && field.properties.length > 0 && (_jsxs("div", { className: "mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300", children: [_jsx("span", { className: "font-semibold uppercase tracking-wide text-slate-500", children: "Object Properties" }), _jsx("pre", { className: "mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words text-xs text-emerald-200", children: JSON.stringify(field.properties, null, 2) })] }))] }, field.name));
                        }), !variant.fields.length && _jsx("li", { children: "No fields proposed yet." })] })] }, variant.schema_id));
    }, [selected, toggleSelection]);
    const renderJsonVariant = useCallback((variant) => {
        const isActive = selected.includes(variant.schema_id);
        const jsonView = JSON.stringify({
            schema_id: variant.schema_id,
            title: variant.title,
            confidence: variant.confidence,
            document_id: variant.document_id,
            document_label: variant.document_label,
            fields: variant.fields,
        }, null, 2);
        return (_jsxs("div", { className: `rounded border p-4 ${isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/70"}`, children: [_jsxs("div", { className: "flex items-center justify-between gap-4", children: [_jsxs("div", { children: [_jsx("h3", { className: "text-base font-semibold text-slate-100", children: variant.title }), _jsxs("p", { className: "text-xs text-slate-400", children: [Math.round(variant.confidence * 100), "% confidence"] })] }), _jsx("button", { type: "button", onClick: () => toggleSelection(variant.schema_id), className: `rounded border px-3 py-1 text-xs font-semibold transition ${isActive
                                ? "border-emerald-400 bg-emerald-500/20 text-emerald-100"
                                : "border-slate-700 bg-slate-800/80 text-slate-300 hover:border-emerald-500 hover:text-emerald-200"}`, children: isActive ? "Selected" : "Select" })] }), _jsx("pre", { className: "mt-3 max-h-64 overflow-auto rounded bg-slate-950/80 p-3 text-xs text-emerald-200", children: jsonView })] }, variant.schema_id));
    }, [selected, toggleSelection]);
    const renderTableVariant = useCallback((variant) => {
        const isActive = selected.includes(variant.schema_id);
        return (_jsxs("div", { className: `rounded border ${isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/60"}`, children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-3", children: [_jsxs("div", { children: [_jsx("h3", { className: "text-base font-semibold text-slate-100", children: variant.title }), _jsxs("p", { className: "text-xs text-slate-400", children: [Math.round(variant.confidence * 100), "% confidence \u00B7 ", variant.fields.length, " fields"] })] }), _jsx("button", { type: "button", onClick: () => toggleSelection(variant.schema_id), className: `rounded border px-3 py-1 text-xs font-semibold transition ${isActive
                                ? "border-emerald-400 bg-emerald-500/20 text-emerald-100"
                                : "border-slate-700 bg-slate-800/80 text-slate-300 hover:border-emerald-500 hover:text-emerald-200"}`, children: isActive ? "Selected" : "Select" })] }), _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "min-w-full divide-y divide-slate-800 text-sm text-slate-200", children: [_jsx("thead", { className: "bg-slate-900/80 text-xs uppercase tracking-wide text-slate-400", children: _jsxs("tr", { children: [_jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Field Name" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Title" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Type" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Category" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Description" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Required" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Nullable" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Format" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Unit" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Source" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Enum Values" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Regex" }), _jsx("th", { className: "px-4 py-2 text-left font-semibold", children: "Sample Value" })] }) }), _jsx("tbody", { className: "divide-y divide-slate-800", children: variant.fields.length > 0 ? (variant.fields.map((field) => (_jsxs("tr", { className: "hover:bg-slate-900/70", children: [_jsx("td", { className: "px-4 py-2 font-mono text-xs text-slate-300", children: field.name }), _jsx("td", { className: "px-4 py-2", children: field.title ?? field.name }), _jsx("td", { className: "px-4 py-2 uppercase text-slate-400", children: field.type }), _jsx("td", { className: "px-4 py-2", children: field.category ? (_jsx("span", { className: "rounded-full bg-slate-800 px-2 py-0.5 text-[11px] uppercase tracking-wide text-slate-300", children: field.category })) : (_jsx("span", { className: "text-slate-500", children: "\u2014" })) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.description ?? _jsx("span", { className: "text-slate-500", children: "\u2014" }) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.required ? _jsx("span", { className: "text-emerald-200", children: "Yes" }) : "No" }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.nullable ? _jsx("span", { className: "text-amber-300", children: "Yes" }) : "No" }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.format ?? _jsx("span", { className: "text-slate-500", children: "\u2014" }) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.unit ?? _jsx("span", { className: "text-slate-500", children: "\u2014" }) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.source_section ?? _jsx("span", { className: "text-slate-500", children: "\u2014" }) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: Array.isArray(field.enum_values) && field.enum_values.length > 0 ? (_jsx("span", { children: field.enum_values.map((value) => stringifyValue(value)).join(", ") })) : (_jsx("span", { className: "text-slate-500", children: "\u2014" })) }), _jsx("td", { className: "px-4 py-2 text-xs text-slate-400", children: field.regex ?? _jsx("span", { className: "text-slate-500", children: "\u2014" }) }), _jsx("td", { className: "px-4 py-2 text-xs text-emerald-200", children: field.sample_value !== undefined && field.sample_value !== null ? (_jsx("span", { className: "font-mono", children: stringifyValue(field.sample_value) })) : (_jsx("span", { className: "text-slate-500", children: "\u2014" })) })] }, `${variant.schema_id}-${field.name}`)))) : (_jsx("tr", { children: _jsx("td", { colSpan: 13, className: "px-4 py-4 text-center text-sm text-slate-500", children: "No fields proposed yet." }) })) })] }) })] }, variant.schema_id));
    }, [selected, toggleSelection]);
    if (!batchId) {
        return null;
    }
    const renderEmptyState = (message) => (_jsx("p", { className: "mt-6 text-sm text-slate-500", children: message }));
    const renderCardsForDocuments = () => (_jsx("div", { className: "space-y-8", children: documentGroups.map((group) => (_jsxs("section", { children: [_jsxs("h3", { className: "text-sm font-semibold uppercase tracking-wide text-slate-400", children: ["Document \u00B7 ", group.label] }), _jsx("div", { className: "mt-3 grid gap-4 md:grid-cols-2", children: group.variants.map((variant) => renderCardVariant(variant)) })] }, group.documentId))) }));
    const renderJsonForDocuments = () => (_jsx("div", { className: "space-y-6", children: documentGroups.map((group) => (_jsxs("section", { children: [_jsxs("h3", { className: "text-sm font-semibold uppercase tracking-wide text-slate-400", children: ["Document \u00B7 ", group.label] }), _jsx("div", { className: "mt-3 space-y-4", children: group.variants.map((variant) => renderJsonVariant(variant)) })] }, group.documentId))) }));
    const renderTableForDocuments = () => (_jsx("div", { className: "space-y-6", children: documentGroups.map((group) => (_jsxs("section", { children: [_jsxs("h3", { className: "text-sm font-semibold uppercase tracking-wide text-slate-400", children: ["Document \u00B7 ", group.label] }), _jsx("div", { className: "mt-3 space-y-4", children: group.variants.map((variant) => renderTableVariant(variant)) })] }, group.documentId))) }));
    const renderUnifiedContent = () => {
        if (!hasUnifiedSchemas) {
            return renderEmptyState("No unified schema proposals yet. They appear once all documents finish processing.");
        }
        if (viewMode === "cards") {
            return (_jsx("div", { className: "space-y-4 md:grid md:grid-cols-2 md:gap-4 md:space-y-0", children: unifiedVariants.map((variant) => renderCardVariant(variant)) }));
        }
        if (viewMode === "json") {
            return (_jsx("div", { className: "space-y-4", children: unifiedVariants.map((variant) => renderJsonVariant(variant)) }));
        }
        return (_jsx("div", { className: "space-y-4", children: unifiedVariants.map((variant) => renderTableVariant(variant)) }));
    };
    const renderDocumentContent = () => {
        if (!hasDocumentSchemas) {
            return renderEmptyState("No individual document schemas yet. Upload or wait for ingestion to finish.");
        }
        if (viewMode === "cards") {
            return renderCardsForDocuments();
        }
        if (viewMode === "json") {
            return renderJsonForDocuments();
        }
        return renderTableForDocuments();
    };
    const renderContent = () => {
        if (isLoading) {
            return renderEmptyState("Loading schema proposals…");
        }
        if (variants.length === 0) {
            return renderEmptyState("No schema proposals yet. They will appear once profiling and synthesis complete.");
        }
        return scope === "documents" ? renderDocumentContent() : renderUnifiedContent();
    };
    return (_jsxs("section", { className: "rounded-lg border border-slate-800 bg-slate-900/40 p-6", children: [_jsxs("header", { className: "flex flex-col gap-4 border-b border-slate-800 pb-4 md:flex-row md:items-center md:justify-between", children: [_jsxs("div", { className: "flex flex-col gap-3 md:flex-row md:items-center md:gap-6", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold", children: "Schema Proposals" }), _jsx("p", { className: "text-sm text-slate-400", children: "Review generated data models for individual documents or the unified batch." })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-3", children: [_jsxs("div", { className: "inline-flex overflow-hidden rounded border border-slate-700", children: [_jsx("button", { type: "button", className: `px-3 py-1 text-xs font-semibold transition ${scope === "documents"
                                                    ? "bg-emerald-500 text-slate-950"
                                                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"}`, onClick: () => setScope("documents"), disabled: !hasDocumentSchemas, children: "Documents" }), _jsx("button", { type: "button", className: `px-3 py-1 text-xs font-semibold transition ${scope === "unified"
                                                    ? "bg-emerald-500 text-slate-950"
                                                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"}`, onClick: () => setScope("unified"), disabled: !hasUnifiedSchemas, children: "Unified" })] }), _jsxs("div", { className: "inline-flex overflow-hidden rounded border border-slate-700", children: [_jsx("button", { type: "button", className: `px-3 py-1 text-xs font-semibold transition ${viewMode === "cards"
                                                    ? "bg-emerald-500 text-slate-950"
                                                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"}`, onClick: () => setViewMode("cards"), children: "Default" }), _jsx("button", { type: "button", className: `px-3 py-1 text-xs font-semibold transition ${viewMode === "json"
                                                    ? "bg-emerald-500 text-slate-950"
                                                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"}`, onClick: () => setViewMode("json"), children: "JSON" }), _jsx("button", { type: "button", className: `px-3 py-1 text-xs font-semibold transition ${viewMode === "table"
                                                    ? "bg-emerald-500 text-slate-950"
                                                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"}`, onClick: () => setViewMode("table"), children: "Table" })] })] })] }), _jsx("button", { className: "rounded bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400", onClick: () => submitSelection(), disabled: !selected.length || isPending, children: "Confirm Selection" })] }), isGenerating && (_jsxs("div", { className: "mt-4 flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200", children: [_jsx("span", { className: "h-2 w-2 animate-pulse rounded-full bg-emerald-400" }), _jsx("span", { children: schemaStage?.message ?? "Generating schema proposals…" })] })), isFailed && (_jsxs("div", { className: "mt-4 flex items-center gap-2 rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200", children: [_jsx("span", { className: "h-2 w-2 rounded-full bg-rose-400" }), _jsx("span", { children: schemaStage?.message ?? "Schema synthesis failed. Check the worker logs for details." })] })), _jsx("div", { className: "mt-6 space-y-6", children: renderContent() })] }));
};
