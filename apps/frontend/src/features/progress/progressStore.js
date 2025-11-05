import { create } from "zustand";
export const useProgressStore = create((set) => ({
    batches: {},
    addEvent: (batchId, event) => set((state) => {
        const current = state.batches[batchId] ?? { events: [], stages: {} };
        const nextSnapshot = {
            status: event.status,
            progress: event.progress ?? 0,
            message: event.message,
            timestamp: event.timestamp,
            documentId: event.documentId,
            payload: event.payload,
        };
        return {
            batches: {
                ...state.batches,
                [batchId]: {
                    events: [...current.events, event],
                    stages: {
                        ...current.stages,
                        [event.stage]: nextSnapshot,
                    },
                },
            },
        };
    }),
    resetBatch: (batchId) => set((state) => {
        if (!state.batches[batchId]) {
            return state;
        }
        const { [batchId]: _removed, ...rest } = state.batches;
        return { batches: rest };
    }),
}));
export const selectStageSnapshot = (batchId, stage) => useProgressStore((state) => (batchId ? state.batches[batchId]?.stages[stage] : undefined));
