import { useCallback, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient } from "../../services/api";

export interface DocumentSummaryItem {
  document_id: string;
  filename: string;
  status: string;
  summary?: string | null;
  summary_highlights?: string[] | null;
  summary_generated_at?: string | null;
  word_count?: number | null;
  character_count?: number | null;
  size_bytes?: number | null;
  content_type?: string | null;
  created_at: string;
  updated_at: string;
}

interface DocumentSummaryListResponse {
  batch_id: string;
  documents: DocumentSummaryItem[];
}

export interface DocumentAnalysisResultItem {
  document_id: string;
  status: string;
  reason: string;
}

export interface DocumentAnalysisResponse {
  batch_id: string;
  queued: string[];
  skipped: DocumentAnalysisResultItem[];
  missing: string[];
}

type StartAnalysisArgs = string[] | undefined;

export const useBatchDocuments = (batchId: string | null) => {
  const queryClient = useQueryClient();
  const queryKey = ["batch-documents", batchId];

  const summariesQuery = useQuery<DocumentSummaryListResponse>({
    queryKey,
    enabled: Boolean(batchId),
    queryFn: async () => {
      if (!batchId) {
        return { batch_id: "", documents: [] };
      }
      const { data } = await apiClient.get<DocumentSummaryListResponse>(
        `/batches/${batchId}/documents`
      );
      return data;
    },
    refetchInterval: (query) => {
      const documentsInState = query.state.data?.documents ?? [];
      const hasInFlight = documentsInState.some((document) =>
        ["summarizing", "analysis_queued", "processing"].includes(document.status)
      );
      return hasInFlight ? 4000 : false;
    }
  });

  const analysisMutation = useMutation<DocumentAnalysisResponse, Error, StartAnalysisArgs>({
    mutationFn: async (documentIds) => {
      if (!batchId) {
        throw new Error("A batch must be created before starting analysis.");
      }
      const payload =
        documentIds && documentIds.length
          ? { document_ids: documentIds }
          : {};
      const { data } = await apiClient.post<DocumentAnalysisResponse>(
        `/batches/${batchId}/analysis/start`,
        payload
      );
      return data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey });
    }
  });

  const removeSummaryMutation = useMutation<DocumentSummaryItem, Error, string>({
    mutationFn: async (documentId) => {
      if (!batchId) {
        throw new Error("A batch must be created before removing a summary.");
      }
      const { data } = await apiClient.delete<DocumentSummaryItem>(
        `/batches/${batchId}/documents/${documentId}/summary`
      );
      return data;
    },
    onSuccess: (updatedDocument) => {
      queryClient.setQueryData<DocumentSummaryListResponse>(queryKey, (previous) => {
        if (!previous) {
          return previous;
        }
        return {
          ...previous,
          documents: previous.documents.map((document) =>
            document.document_id === updatedDocument.document_id ? updatedDocument : document
          )
        };
      });
    }
  });

  const documents = summariesQuery.data?.documents ?? [];
  const readyDocuments = useMemo(
    () => documents.filter((document) => document.status === "ready_for_analysis"),
    [documents]
  );

  const startAnalysis = useCallback(
    async (documentIds?: string[]) => {
      const result = await analysisMutation.mutateAsync(documentIds);
      await summariesQuery.refetch();
      return result;
    },
    [analysisMutation, summariesQuery]
  );

  const removeSummary = useCallback(
    async (documentId: string) => {
      const result = await removeSummaryMutation.mutateAsync(documentId);
      await summariesQuery.refetch();
      return result;
    },
    [removeSummaryMutation, summariesQuery]
  );

  return {
    documents,
    readyDocuments,
    isLoading: summariesQuery.isLoading,
    isFetching: summariesQuery.isFetching,
    refetch: summariesQuery.refetch,
    startAnalysis,
    isStartingAnalysis: analysisMutation.isPending,
    removeSummary,
    isRemovingSummary: removeSummaryMutation.isPending,
  };
};
