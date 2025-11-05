import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../../services/api";

export interface SourceTableSummary {
  table_name?: string;
  record_count?: number;
  page_number?: number | null;
  element_id?: string | null;
  coverage?: number;
  matched_columns?: Record<string, string>;
  selected?: boolean;
  llm?: Record<string, unknown>;
}

export interface ExtractionAgentResultsSummary {
  records: Array<Record<string, unknown>>;
  matched_fields: string[];
  missing_fields: string[];
  source_tables: SourceTableSummary[];
  strategy: string;
  confidence?: number | null;
  notes?: string | null;
  metrics?: Record<string, unknown>;
  llm?: Record<string, unknown>;
}

export interface ExtractionAgentPayload {
  batch_id: string;
  document: {
    id: string;
    filename?: string | null;
    workflow_run_id?: string | null;
  };
  schema: {
    id: string;
    title?: string | null;
    confidence?: number | null;
    definition?: Record<string, unknown>;
  };
  results: ExtractionAgentResultsSummary;
  schema_snapshot: unknown[];
  generated_at?: string | null;
}

export interface ExtractionAgentOutput {
  extraction_job_id: string;
  document_id: string;
  document_filename?: string | null;
  schema_id: string;
  confidence?: number | null;
  payload: ExtractionAgentPayload;
  created_at: string;
  updated_at: string;
}

export interface ExtractionResultsResponse {
  batch_id: string;
  outputs: ExtractionAgentOutput[];
}

export const useExtractionResults = (batchId: string | null) => {
  const query = useQuery<ExtractionResultsResponse>({
    queryKey: ["extraction-results", batchId],
    enabled: Boolean(batchId),
    queryFn: async () => {
      if (!batchId) {
        return { batch_id: "", outputs: [] };
      }
      const { data } = await apiClient.get<ExtractionResultsResponse>(
        `/batches/${batchId}/extraction/results`,
      );
      return data;
    },
    staleTime: 10_000,
  });

  const outputsByDocument = useMemo(() => {
    const map = new Map<string, ExtractionAgentOutput[]>();
    const outputs = query.data?.outputs ?? [];
    for (const output of outputs) {
      const list = map.get(output.document_id);
      if (list) {
        list.push(output);
      } else {
        map.set(output.document_id, [output]);
      }
    }
    return map;
  }, [query.data]);

  return {
    ...query,
    outputsByDocument,
  };
};
