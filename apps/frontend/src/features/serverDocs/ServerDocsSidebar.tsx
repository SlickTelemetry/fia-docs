import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import { apiClient } from "../../services/api";

interface ServerDocumentNode {
  name: string;
  path: string;
  is_dir: boolean;
  size_bytes?: number;
  modified_at?: string;
  children?: ServerDocumentNode[];
}

interface ServerDocumentTreeResponse {
  root: string;
  entries: ServerDocumentNode[];
}

interface ServerDocsSidebarProps {
  batchId: string | null;
  ensureBatch: () => Promise<string>;
  onBatchResolved?: (batchId: string) => void;
  className?: string;
}

export const ServerDocsSidebar = ({ batchId, ensureBatch, onBatchResolved, className }: ServerDocsSidebarProps) => {
  const [selectedPaths, setSelectedPaths] = useState<Set<string>>(new Set());
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [pollingEnabled, setPollingEnabled] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<ServerDocumentTreeResponse>({
    queryKey: ["server-documents"],
    queryFn: async () => {
      const { data } = await apiClient.get<ServerDocumentTreeResponse>("/storage/server-docs");
      return data;
    },
    refetchInterval: pollingEnabled ? 5000 : false,
  });

  const { mutateAsync: ingestFromServer, isPending: isIngesting } = useMutation({
    mutationFn: async (paths: string[]) => {
      const id = await ensureBatch();
      onBatchResolved?.(id);
      await Promise.all(
        paths.map((path) =>
          apiClient.post(`/batches/${id}/documents/from-server`, { filename: path })
        )
      );
      return id;
    },
    onSuccess: () => {
      setStatusMessage("Selected documents submitted for ingestion.");
    },
    onError: (error: unknown) => {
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

  return (
    <aside className={`flex h-full min-h-0 w-full flex-col rounded-lg border border-slate-800 bg-slate-900/40 p-6 lg:w-72 xl:w-80 ${className ?? ""}`}>
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">Server Documents</h2>
          <p className="text-sm text-slate-400">Browse files available on the server.</p>
        </div>
        <button
          className="rounded border border-slate-700 p-2 text-slate-300 hover:border-emerald-500 hover:text-emerald-300"
          onClick={() => refetch()}
          aria-label="Refresh server documents"
        >
          <svg className="h-3 w-3" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
            <path
              fillRule="evenodd"
              d="M4 4a7 7 0 019.95-.636.75.75 0 01-1.04 1.08A5.5 5.5 0 105.5 15H7a.75.75 0 010 1.5H5.5A7 7 0 014 4zm11.5 1.5a.75.75 0 011.5 0V11a.75.75 0 01-.75.75H12a.75.75 0 010-1.5h2.19A5.5 5.5 0 116.09 6.556a.75.75 0 01-1.18-.914A7 7 0 1017 11.5V6.5z"
              clipRule="evenodd"
            />
          </svg>
        </button>
      </div>
      <label className="mt-3 flex items-center gap-2 text-xs text-slate-400">
        <input
          type="checkbox"
          className="h-3 w-3 rounded border border-slate-600 bg-slate-900"
          checked={pollingEnabled}
          onChange={(event) => setPollingEnabled(event.target.checked)}
        />
        Auto-refresh
      </label>
      <div className="mt-4 space-y-3 lg:my-4">
        <button
          className="w-full rounded bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
          onClick={handleAnalyzeClick}
          disabled={!selectedPaths.size || isIngesting}
        >
          {isIngesting ? "Queuing…" : "Analyze Selected"}
        </button>
        {selectedCount > 0 && (
          <div className="rounded border border-slate-800 bg-slate-950/60 p-2 text-xs text-slate-400">
            <button
              type="button"
              onClick={() => setDrawerOpen((prev) => !prev)}
              className="flex w-full items-center justify-between gap-2 rounded px-1 py-1 text-left text-slate-200 hover:bg-slate-800/40"
            >
              <span className="font-semibold">Selected documents</span>
              <span className="flex items-center gap-2 text-[11px] text-slate-400">
                <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-300">
                  {selectedCount}
                </span>
                <svg
                  className={`h-3 w-3 transition-transform ${drawerOpen ? "" : "-rotate-90"}`}
                  viewBox="0 0 20 20"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path
                    fillRule="evenodd"
                    d="M5.23 7.21a.75.75 0 011.06.02L10 10.94l3.71-3.71a.75.75 0 011.08 1.04l-4.25 4.25a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z"
                    clipRule="evenodd"
                  />
                </svg>
              </span>
            </button>
            {drawerOpen && (
              <ul className="mt-2 max-h-40 space-y-1 overflow-y-auto pr-2 text-slate-300">
                {Array.from(selectedPaths).map((path) => (
                  <li key={path} className="block truncate">
                    {path}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        {statusMessage && <p className="text-xs text-slate-400">{statusMessage}</p>}
        {batchId && <p className="text-xs text-slate-500">Active batch: {batchId}</p>}
      </div>
      <div className="mt-4 flex-1 min-h-0 overflow-y-auto rounded border border-slate-800 bg-slate-950/40 p-3 text-sm text-slate-300">
        {isLoading && <p>Loading server files…</p>}
        {isError && <p className="text-rose-400">Failed to load server documents.</p>}
        {!isLoading && !isError && treeEntries.length === 0 && (
          <p className="text-slate-500">No files found in the server directory.</p>
        )}
        {!isLoading && !isError && treeEntries.length > 0 && (
          <DocumentTree
            nodes={treeEntries}
            selectedPaths={selectedPaths}
            onToggle={(path) =>
              setSelectedPaths((prev) => {
                const next = new Set(prev);
                if (next.has(path)) {
                  next.delete(path);
                } else {
                  next.add(path);
                }
                return next;
              })
            }
          />
        )}
      </div>
      
    </aside>
  );
};

interface DocumentTreeProps {
  nodes: ServerDocumentNode[];
  selectedPaths: Set<string>;
  onToggle: (path: string) => void;
  depth?: number;
}

const DocumentTree = ({ nodes, selectedPaths, onToggle, depth = 0 }: DocumentTreeProps) => {
  return (
    <ul className={depth === 0 ? "space-y-1" : "space-y-1 pl-4 border-l border-slate-800"}>
      {nodes.map((node) => (
        <DocumentTreeNode
          key={node.path}
          node={node}
          selectedPaths={selectedPaths}
          onToggle={onToggle}
          depth={depth}
        />
      ))}
    </ul>
  );
};

interface DocumentTreeNodeProps {
  node: ServerDocumentNode;
  selectedPaths: Set<string>;
  onToggle: (path: string) => void;
  depth: number;
}

const DocumentTreeNode = ({
  node,
  selectedPaths,
  onToggle,
  depth,
}: DocumentTreeNodeProps): JSX.Element => {
  const [open, setOpen] = useState(false);
  const isSelected = selectedPaths.has(node.path);
  const formattedDate = node.modified_at ? new Date(node.modified_at).toLocaleString() : undefined;

  if (node.is_dir) {
    return (
      <li>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          className="flex w-full min-w-0 items-center justify-between rounded px-2 py-1 text-left font-medium text-slate-200 hover:bg-slate-800/60"
        >
          <span className="block truncate">{node.name}</span>
          <span className="text-xs text-slate-500">{open ? "−" : "+"}</span>
        </button>
        {open && node.children && node.children.length > 0 && (
          <DocumentTree nodes={node.children} selectedPaths={selectedPaths} onToggle={onToggle} depth={depth + 1} />
        )}
        {open && node.children && node.children.length === 0 && (
          <p className="pl-4 text-xs text-slate-500">Empty folder</p>
        )}
      </li>
    );
  }

  return (
    <li>
      <button
        type="button"
        onClick={() => onToggle(node.path)}
        className={`flex w-full min-w-0 flex-col rounded px-2 py-1 text-left ${
          isSelected ? "border border-emerald-500 bg-emerald-500/10" : "hover:bg-slate-800/60"
        }`}
      >
        <span className="block truncate text-slate-200">{node.name}</span>
        <span className="text-xs text-slate-500">
          {formatSize(node.size_bytes)}
          {formattedDate ? ` · ${formattedDate}` : ""}
        </span>
      </button>
    </li>
  );
};

const formatSize = (size?: number) => {
  if (!size) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let index = 0;
  let value = size;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
};
