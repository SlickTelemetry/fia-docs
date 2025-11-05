import { useCallback, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "../../services/api";
export const useBatchDocuments = (batchId) => {
    const queryClient = useQueryClient();
    const queryKey = ["batch-documents", batchId];
    const summariesQuery = useQuery({
        queryKey,
        enabled: Boolean(batchId),
        queryFn: async () => {
            if (!batchId) {
                return { batch_id: "", documents: [] };
            }
            const { data } = await apiClient.get(`/batches/${batchId}/documents`);
            return data;
        },
        refetchInterval: (query) => {
            const documentsInState = query.state.data?.documents ?? [];
            const hasInFlight = documentsInState.some((document) => ["summarizing", "analysis_queued", "processing"].includes(document.status));
            return hasInFlight ? 4000 : false;
        }
    });
    const analysisMutation = useMutation({
        mutationFn: async (documentIds) => {
            if (!batchId) {
                throw new Error("A batch must be created before starting analysis.");
            }
            const payload = documentIds && documentIds.length
                ? { document_ids: documentIds }
                : {};
            const { data } = await apiClient.post(`/batches/${batchId}/analysis/start`, payload);
            return data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey });
        }
    });
    const removeSummaryMutation = useMutation({
        mutationFn: async (documentId) => {
            if (!batchId) {
                throw new Error("A batch must be created before removing a summary.");
            }
            const { data } = await apiClient.delete(`/batches/${batchId}/documents/${documentId}/summary`);
            return data;
        },
        onSuccess: (updatedDocument) => {
            queryClient.setQueryData(queryKey, (previous) => {
                if (!previous) {
                    return previous;
                }
                return {
                    ...previous,
                    documents: previous.documents.map((document) => document.document_id === updatedDocument.document_id ? updatedDocument : document)
                };
            });
        }
    });
    const documents = summariesQuery.data?.documents ?? [];
    const readyDocuments = useMemo(() => documents.filter((document) => document.status === "ready_for_analysis"), [documents]);
    const startAnalysis = useCallback(async (documentIds) => {
        const result = await analysisMutation.mutateAsync(documentIds);
        await summariesQuery.refetch();
        return result;
    }, [analysisMutation, summariesQuery]);
    const removeSummary = useCallback(async (documentId) => {
        const result = await removeSummaryMutation.mutateAsync(documentId);
        await summariesQuery.refetch();
        return result;
    }, [removeSummaryMutation, summariesQuery]);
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
