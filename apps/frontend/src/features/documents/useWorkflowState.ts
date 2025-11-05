import { useQuery } from "@tanstack/react-query";

import type { DocumentWorkflowState } from "@ai-doc/common";

import { apiClient } from "../../services/api";

export const buildWorkflowQueryKey = (batchId: string | null, documentId: string | null) => [
  "workflow-state",
  batchId,
  documentId,
];

export const useWorkflowState = (
  batchId: string | null,
  documentId: string | null,
  enabled: boolean,
) => {
  return useQuery<DocumentWorkflowState | null>({
    queryKey: buildWorkflowQueryKey(batchId, documentId),
    enabled: Boolean(batchId && documentId && enabled),
    queryFn: async () => {
      if (!batchId || !documentId) {
        return null;
      }
      const { data } = await apiClient.get<DocumentWorkflowState>(
        `/batches/${batchId}/documents/${documentId}/workflow`,
      );
      return data ?? null;
    },
    staleTime: 10_000,
  });
};
