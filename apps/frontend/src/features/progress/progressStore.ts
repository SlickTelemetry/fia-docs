import { create } from "zustand";

import type { ProgressEventPayload } from "@ai-doc/common";
import type { ProgressStatus } from "@ai-doc/common";

type StageName = ProgressEventPayload["stage"];

interface StageSnapshot {
  status: ProgressStatus | undefined;
  progress: number;
  message?: string;
  timestamp?: string;
  documentId?: string;
  payload?: Record<string, unknown>;
}

interface BatchProgress {
  events: ProgressEventPayload[];
  stages: Record<StageName, StageSnapshot>;
}

interface ProgressStore {
  batches: Record<string, BatchProgress>;
  addEvent: (batchId: string, event: ProgressEventPayload) => void;
  resetBatch: (batchId: string) => void;
}

export const useProgressStore = create<ProgressStore>((set) => ({
  batches: {},
  addEvent: (batchId, event) =>
    set((state) => {
      const current = state.batches[batchId] ?? { events: [], stages: {} };
      const nextSnapshot: StageSnapshot = {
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
  resetBatch: (batchId) =>
    set((state) => {
      if (!state.batches[batchId]) {
        return state;
      }
      const { [batchId]: _removed, ...rest } = state.batches;
      return { batches: rest };
    }),
}));

export const selectStageSnapshot = (batchId: string | null, stage: StageName) =>
  useProgressStore((state) => (batchId ? state.batches[batchId]?.stages[stage] : undefined));
