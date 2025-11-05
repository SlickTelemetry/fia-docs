import { useMutation, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { SchemaVariant } from "../../types/schema";
import { apiClient } from "../../services/api";
import { selectStageSnapshot, useProgressStore } from "../progress/progressStore";

interface Props {
  batchId: string | null;
}

interface SchemaProposalResponse {
  batch_id: string;
  variants: SchemaVariant[];
}

interface SchemaSelectionResponse {
  batch_id: string;
  schema_ids: string[];
  status: string;
}

const schemaQueryKey = (batchId: string | null) => ["schema-proposals", batchId];

type DocumentGroup = {
  documentId: string;
  label: string;
  variants: SchemaVariant[];
};

type Scope = "documents" | "unified";

type ViewMode = "cards" | "json" | "table";

const stringifyValue = (value: unknown): string => {
  if (value === null) return "null";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
};

export const SchemaPanel = ({ batchId }: Props) => {
  const [selected, setSelected] = useState<string[]>([]);
  const [viewMode, setViewMode] = useState<ViewMode>("cards");
  const [scope, setScope] = useState<Scope>("documents");
  const schemaStage = selectStageSnapshot(batchId, "schema_synthesis");

  const { data, isLoading, refetch } = useQuery({
    queryKey: schemaQueryKey(batchId),
    enabled: Boolean(batchId),
    queryFn: async () => {
      const { data } = await apiClient.get<SchemaProposalResponse>(`/batches/${batchId}/schemas`);
      return data;
    },
    refetchOnWindowFocus: false,
    staleTime: 0,
  });

  const { mutate: submitSelection, isPending } = useMutation({
    mutationFn: async () => {
      if (!batchId) return null;
      const { data } = await apiClient.post<SchemaSelectionResponse>(
        `/batches/${batchId}/schemas/select`,
        {
          schema_ids: selected,
        }
      );
      return data;
    },
  });

  const variants = useMemo(() => data?.variants ?? [], [data]);
  const schemaStatus = schemaStage?.status;
  const isGenerating = schemaStatus === "processing" || schemaStatus === "retrying";
  const isFailed = schemaStatus === "failed";
  const statusRef = useRef(schemaStatus);

  const documentSchemaEventCount = useProgressStore((state) => {
    if (!batchId) return 0;
    const events = state.batches[batchId]?.events ?? [];
    return events.filter(
      (event) => event.stage === "schema_synthesis" && event.payload?.scope === "document"
    ).length;
  });
  const documentEventRef = useRef(documentSchemaEventCount);

  useEffect(() => {
    if (!batchId) {
      return;
    }
    const previous = statusRef.current;
    statusRef.current = schemaStatus;

    const shouldRefetch =
      (schemaStatus === "completed" || schemaStatus === "retrying") && schemaStatus !== previous;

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
    const perDocument = new Map<string, DocumentGroup>();
    const unified: SchemaVariant[] = [];

    for (const variant of variants) {
      if (variant.document_id) {
        const entry = perDocument.get(variant.document_id) ?? {
          documentId: variant.document_id,
          label:
            variant.document_label ?? `Document ${variant.document_id.slice(0, 6).toUpperCase()}`,
          variants: [],
        };
        if (!entry.label && variant.document_label) {
          entry.label = variant.document_label;
        }
        entry.variants.push(variant);
        perDocument.set(variant.document_id, entry);
      } else {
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
    } else if (scope === "unified" && !hasUnifiedSchemas && hasDocumentSchemas) {
      setScope("documents");
    }
  }, [scope, hasDocumentSchemas, hasUnifiedSchemas]);

  const toggleSelection = useCallback((schemaId: string) => {
    setSelected((prev) =>
      prev.includes(schemaId) ? prev.filter((id) => id !== schemaId) : [...prev, schemaId]
    );
  }, []);

  const renderCardVariant = useCallback(
    (variant: SchemaVariant) => {
      const isActive = selected.includes(variant.schema_id);
      return (
        <article
          key={variant.schema_id}
          className={`cursor-pointer rounded border p-4 transition hover:border-emerald-500 ${
            isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/80"
          }`}
          onClick={() => toggleSelection(variant.schema_id)}
        >
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-slate-100">{variant.title}</h3>
            <span className="text-xs text-slate-400">
              {Math.round(variant.confidence * 100)}% confidence
            </span>
          </div>
          <ul className="mt-3 space-y-2 text-xs text-slate-400">
            {variant.fields.map((field) => {
              const badges: string[] = [];
              if (field.required) badges.push("Required");
              if (field.nullable) badges.push("Nullable");
              if (field.format) badges.push(`Format: ${field.format}`);
              if (field.unit) badges.push(`Unit: ${field.unit}`);

              const sampleValue = field.sample_value;
              const sampleText = sampleValue === undefined ? "" : stringifyValue(sampleValue);
              const isComplexSample =
                sampleValue !== undefined && sampleValue !== null && typeof sampleValue === "object";

              const enumValues = Array.isArray(field.enum_values) ? field.enum_values : undefined;

              return (
                <li key={field.name} className="rounded border border-slate-800 bg-slate-950/40 px-3 py-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-200">{field.title ?? field.name}</span>
                    <span className="text-[10px] uppercase tracking-wide text-slate-500">{field.type}</span>
                  </div>
                  {(field.category || field.description) && (
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] leading-snug text-slate-400">
                      {field.category && (
                        <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-300">
                          {field.category}
                        </span>
                      )}
                      {field.description && <span>{field.description}</span>}
                    </div>
                  )}
                  {badges.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2 text-[11px]">
                      {badges.map((badge) => (
                        <span
                          key={badge}
                          className="rounded-full border border-slate-700 bg-slate-900/70 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-200"
                        >
                          {badge}
                        </span>
                      ))}
                    </div>
                  )}
                  {field.source_section && (
                    <p className="mt-2 text-[11px] text-slate-500">
                      Source: <span className="text-slate-300">{field.source_section}</span>
                    </p>
                  )}
                  {field.regex && (
                    <p className="mt-2 text-[11px] text-slate-500">
                      Regex: <code className="text-slate-200">{field.regex}</code>
                    </p>
                  )}
                  {enumValues && enumValues.length > 0 && (
                    <div className="mt-2 text-[11px] text-slate-400">
                      <span className="font-semibold uppercase tracking-wide text-slate-500">Enum Values:</span>
                      <div className="mt-1 flex flex-wrap gap-2">
                        {enumValues.map((value, index) => (
                          <code key={index} className="rounded bg-slate-900 px-2 py-0.5 text-xs text-emerald-200">
                            {stringifyValue(value)}
                          </code>
                        ))}
                      </div>
                    </div>
                  )}
                  {sampleValue !== undefined && sampleValue !== null && sampleText && (
                    <div className="mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300">
                      <span className="mr-2 font-semibold uppercase tracking-wide text-slate-500">
                        Sample
                      </span>
                      {isComplexSample ? (
                        <pre className="mt-1 whitespace-pre-wrap break-words text-xs text-emerald-200">
                          {sampleText}
                        </pre>
                      ) : (
                        <span className="font-mono text-xs text-emerald-200">{sampleText}</span>
                      )}
                    </div>
                  )}
                  {field.items && (
                    <div className="mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300">
                      <span className="font-semibold uppercase tracking-wide text-slate-500">Array Items</span>
                      <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-xs text-emerald-200">
                        {JSON.stringify(field.items, null, 2)}
                      </pre>
                    </div>
                  )}
                  {field.properties && field.properties.length > 0 && (
                    <div className="mt-2 rounded border border-slate-800 bg-slate-950/60 px-2 py-1 text-[11px] text-slate-300">
                      <span className="font-semibold uppercase tracking-wide text-slate-500">
                        Object Properties
                      </span>
                      <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words text-xs text-emerald-200">
                        {JSON.stringify(field.properties, null, 2)}
                      </pre>
                    </div>
                  )}
                </li>
              );
            })}
            {!variant.fields.length && <li>No fields proposed yet.</li>}
          </ul>
        </article>
      );
    },
    [selected, toggleSelection]
  );

  const renderJsonVariant = useCallback(
    (variant: SchemaVariant) => {
      const isActive = selected.includes(variant.schema_id);
      const jsonView = JSON.stringify(
        {
          schema_id: variant.schema_id,
          title: variant.title,
          confidence: variant.confidence,
          document_id: variant.document_id,
          document_label: variant.document_label,
          fields: variant.fields,
        },
        null,
        2
      );

      return (
        <div
          key={variant.schema_id}
          className={`rounded border p-4 ${
            isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/70"
          }`}
        >
          <div className="flex items-center justify-between gap-4">
            <div>
              <h3 className="text-base font-semibold text-slate-100">{variant.title}</h3>
              <p className="text-xs text-slate-400">
                {Math.round(variant.confidence * 100)}% confidence
              </p>
            </div>
            <button
              type="button"
              onClick={() => toggleSelection(variant.schema_id)}
              className={`rounded border px-3 py-1 text-xs font-semibold transition ${
                isActive
                  ? "border-emerald-400 bg-emerald-500/20 text-emerald-100"
                  : "border-slate-700 bg-slate-800/80 text-slate-300 hover:border-emerald-500 hover:text-emerald-200"
              }`}
            >
              {isActive ? "Selected" : "Select"}
            </button>
          </div>
          <pre className="mt-3 max-h-64 overflow-auto rounded bg-slate-950/80 p-3 text-xs text-emerald-200">
            {jsonView}
          </pre>
        </div>
      );
    },
    [selected, toggleSelection]
  );

  const renderTableVariant = useCallback(
    (variant: SchemaVariant) => {
      const isActive = selected.includes(variant.schema_id);
      return (
        <div
          key={variant.schema_id}
          className={`rounded border ${
            isActive ? "border-emerald-500 bg-emerald-500/10" : "border-slate-800 bg-slate-900/60"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-4 py-3">
            <div>
              <h3 className="text-base font-semibold text-slate-100">{variant.title}</h3>
              <p className="text-xs text-slate-400">
                {Math.round(variant.confidence * 100)}% confidence · {variant.fields.length} fields
              </p>
            </div>
            <button
              type="button"
              onClick={() => toggleSelection(variant.schema_id)}
              className={`rounded border px-3 py-1 text-xs font-semibold transition ${
                isActive
                  ? "border-emerald-400 bg-emerald-500/20 text-emerald-100"
                  : "border-slate-700 bg-slate-800/80 text-slate-300 hover:border-emerald-500 hover:text-emerald-200"
              }`}
            >
              {isActive ? "Selected" : "Select"}
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-800 text-sm text-slate-200">
              <thead className="bg-slate-900/80 text-xs uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="px-4 py-2 text-left font-semibold">Field Name</th>
                  <th className="px-4 py-2 text-left font-semibold">Title</th>
                  <th className="px-4 py-2 text-left font-semibold">Type</th>
                  <th className="px-4 py-2 text-left font-semibold">Category</th>
                  <th className="px-4 py-2 text-left font-semibold">Description</th>
                  <th className="px-4 py-2 text-left font-semibold">Required</th>
                  <th className="px-4 py-2 text-left font-semibold">Nullable</th>
                  <th className="px-4 py-2 text-left font-semibold">Format</th>
                  <th className="px-4 py-2 text-left font-semibold">Unit</th>
                  <th className="px-4 py-2 text-left font-semibold">Source</th>
                  <th className="px-4 py-2 text-left font-semibold">Enum Values</th>
                  <th className="px-4 py-2 text-left font-semibold">Regex</th>
                  <th className="px-4 py-2 text-left font-semibold">Sample Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {variant.fields.length > 0 ? (
                  variant.fields.map((field) => (
                    <tr key={`${variant.schema_id}-${field.name}`} className="hover:bg-slate-900/70">
                      <td className="px-4 py-2 font-mono text-xs text-slate-300">{field.name}</td>
                      <td className="px-4 py-2">{field.title ?? field.name}</td>
                      <td className="px-4 py-2 uppercase text-slate-400">{field.type}</td>
                      <td className="px-4 py-2">
                        {field.category ? (
                          <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[11px] uppercase tracking-wide text-slate-300">
                            {field.category}
                          </span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.description ?? <span className="text-slate-500">—</span>}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.required ? <span className="text-emerald-200">Yes</span> : "No"}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.nullable ? <span className="text-amber-300">Yes</span> : "No"}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.format ?? <span className="text-slate-500">—</span>}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.unit ?? <span className="text-slate-500">—</span>}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.source_section ?? <span className="text-slate-500">—</span>}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {Array.isArray(field.enum_values) && field.enum_values.length > 0 ? (
                          <span>{field.enum_values.map((value) => stringifyValue(value)).join(", ")}</span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>
                      <td className="px-4 py-2 text-xs text-slate-400">
                        {field.regex ?? <span className="text-slate-500">—</span>}
                      </td>
                      <td className="px-4 py-2 text-xs text-emerald-200">
                        {field.sample_value !== undefined && field.sample_value !== null ? (
                          <span className="font-mono">{stringifyValue(field.sample_value)}</span>
                        ) : (
                          <span className="text-slate-500">—</span>
                        )}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={13} className="px-4 py-4 text-center text-sm text-slate-500">
                      No fields proposed yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      );
    },
    [selected, toggleSelection]
  );

  if (!batchId) {
    return null;
  }

  const renderEmptyState = (message: string) => (
    <p className="mt-6 text-sm text-slate-500">{message}</p>
  );

  const renderCardsForDocuments = () => (
    <div className="space-y-8">
      {documentGroups.map((group) => (
        <section key={group.documentId}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Document · {group.label}
          </h3>
          <div className="mt-3 grid gap-4 md:grid-cols-2">
            {group.variants.map((variant) => renderCardVariant(variant))}
          </div>
        </section>
      ))}
    </div>
  );

  const renderJsonForDocuments = () => (
    <div className="space-y-6">
      {documentGroups.map((group) => (
        <section key={group.documentId}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Document · {group.label}
          </h3>
          <div className="mt-3 space-y-4">
            {group.variants.map((variant) => renderJsonVariant(variant))}
          </div>
        </section>
      ))}
    </div>
  );

  const renderTableForDocuments = () => (
    <div className="space-y-6">
      {documentGroups.map((group) => (
        <section key={group.documentId}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Document · {group.label}
          </h3>
          <div className="mt-3 space-y-4">
            {group.variants.map((variant) => renderTableVariant(variant))}
          </div>
        </section>
      ))}
    </div>
  );

  const renderUnifiedContent = () => {
    if (!hasUnifiedSchemas) {
      return renderEmptyState("No unified schema proposals yet. They appear once all documents finish processing.");
    }

    if (viewMode === "cards") {
      return (
        <div className="space-y-4 md:grid md:grid-cols-2 md:gap-4 md:space-y-0">
          {unifiedVariants.map((variant) => renderCardVariant(variant))}
        </div>
      );
    }

    if (viewMode === "json") {
      return (
        <div className="space-y-4">
          {unifiedVariants.map((variant) => renderJsonVariant(variant))}
        </div>
      );
    }

    return (
      <div className="space-y-4">
        {unifiedVariants.map((variant) => renderTableVariant(variant))}
      </div>
    );
  };

  const renderDocumentContent = () => {
    if (!hasDocumentSchemas) {
      return renderEmptyState(
        "No individual document schemas yet. Upload or wait for ingestion to finish."
      );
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
      return renderEmptyState(
        "No schema proposals yet. They will appear once profiling and synthesis complete."
      );
    }

    return scope === "documents" ? renderDocumentContent() : renderUnifiedContent();
  };

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900/40 p-6">
      <header className="flex flex-col gap-4 border-b border-slate-800 pb-4 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:gap-6">
          <div>
            <h2 className="text-lg font-semibold">Schema Proposals</h2>
            <p className="text-sm text-slate-400">
              Review generated data models for individual documents or the unified batch.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex overflow-hidden rounded border border-slate-700">
              <button
                type="button"
                className={`px-3 py-1 text-xs font-semibold transition ${
                  scope === "documents"
                    ? "bg-emerald-500 text-slate-950"
                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"
                }`}
                onClick={() => setScope("documents")}
                disabled={!hasDocumentSchemas}
              >
                Documents
              </button>
              <button
                type="button"
                className={`px-3 py-1 text-xs font-semibold transition ${
                  scope === "unified"
                    ? "bg-emerald-500 text-slate-950"
                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"
                }`}
                onClick={() => setScope("unified")}
                disabled={!hasUnifiedSchemas}
              >
                Unified
              </button>
            </div>
            <div className="inline-flex overflow-hidden rounded border border-slate-700">
              <button
                type="button"
                className={`px-3 py-1 text-xs font-semibold transition ${
                  viewMode === "cards"
                    ? "bg-emerald-500 text-slate-950"
                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"
                }`}
                onClick={() => setViewMode("cards")}
              >
                Default
              </button>
              <button
                type="button"
                className={`px-3 py-1 text-xs font-semibold transition ${
                  viewMode === "json"
                    ? "bg-emerald-500 text-slate-950"
                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"
                }`}
                onClick={() => setViewMode("json")}
              >
                JSON
              </button>
              <button
                type="button"
                className={`px-3 py-1 text-xs font-semibold transition ${
                  viewMode === "table"
                    ? "bg-emerald-500 text-slate-950"
                    : "bg-slate-900/40 text-slate-400 hover:text-slate-200"
                }`}
                onClick={() => setViewMode("table")}
              >
                Table
              </button>
            </div>
          </div>
        </div>
        <button
          className="rounded bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
          onClick={() => submitSelection()}
          disabled={!selected.length || isPending}
        >
          Confirm Selection
        </button>
      </header>

      {isGenerating && (
        <div className="mt-4 flex items-center gap-2 rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
          <span>{schemaStage?.message ?? "Generating schema proposals…"}</span>
        </div>
      )}
      {isFailed && (
        <div className="mt-4 flex items-center gap-2 rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
          <span className="h-2 w-2 rounded-full bg-rose-400" />
          <span>
            {schemaStage?.message ?? "Schema synthesis failed. Check the worker logs for details."}
          </span>
        </div>
      )}

      <div className="mt-6 space-y-6">{renderContent()}</div>
    </section>
  );
};
