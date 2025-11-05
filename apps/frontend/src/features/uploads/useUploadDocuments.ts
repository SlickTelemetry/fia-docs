import { useMutation } from "@tanstack/react-query";
import { allowedExtensions } from "@ai-doc/common";
import { useCallback, useMemo, useState } from "react";

import { apiClient } from "../../services/api";

type UploadStatus = "pending" | "uploading" | "uploaded" | "error";

export interface UploadItem {
  id: string;
  name: string;
  status: UploadStatus;
  error?: string;
}

interface UseUploadDocumentsOptions {
  onBatchCreated?: (batchId: string) => void;
}

interface BatchResponse {
  batch_id: string;
}

interface UploadResponse {
  batch_id: string;
  document: {
    document_id: string;
    filename: string;
    status: string;
  };
}

const extensionSet = new Set(allowedExtensions.map((ext) => ext.replace(/^\./, "")));

export const useUploadDocuments = ({ onBatchCreated }: UseUploadDocumentsOptions = {}) => {
  const [batchId, setBatchId] = useState<string | null>(null);
  const [uploads, setUploads] = useState<UploadItem[]>([]);

  const { mutateAsync: createBatch, isPending: isCreatingBatch } = useMutation({
    mutationFn: async () => {
      const { data } = await apiClient.post<BatchResponse>("/batches");
      return data.batch_id;
    },
    onSuccess: (id) => {
      setBatchId(id);
      onBatchCreated?.(id);
      setUploads([]);
    }
  });

  const { mutateAsync: uploadDocument, isPending: isUploading } = useMutation({
    mutationFn: async ({ file, currentBatchId }: { file: File; currentBatchId: string }) => {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await apiClient.post<UploadResponse>(
        `/batches/${currentBatchId}/documents`,
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" }
        }
      );
      return data;
    }
  });

  const uploadFiles = useCallback(
    async (files: File[]) => {
      const filtered = files.filter((file) =>
        extensionSet.has(file.name.split(".").pop()?.toLowerCase() || "")
      );
      if (!filtered.length) {
        return;
      }

      const id = batchId ?? (await createBatch());
      const initialUploads = filtered.map<UploadItem>((file) => ({
        id: `${id}-${file.name}`,
        name: file.name,
        status: "pending"
      }));

      setUploads((previous) => [...previous, ...initialUploads]);

      await Promise.all(
        filtered.map(async (file) => {
          const uploadId = `${id}-${file.name}`;
          setUploads((prev) =>
            prev.map((item) =>
              item.id === uploadId
                ? {
                    ...item,
                    status: "uploading"
                  }
                : item
            )
          );
          try {
            await uploadDocument({ file, currentBatchId: id });
            setUploads((prev) =>
              prev.map((item) =>
                item.id === uploadId
                  ? {
                      ...item,
                      status: "uploaded"
                    }
                  : item
              )
            );
          } catch (error) {
            setUploads((prev) =>
              prev.map((item) =>
                item.id === uploadId
                  ? {
                      ...item,
                      status: "error",
                      error: error instanceof Error ? error.message : "Upload failed"
                    }
                  : item
              )
            );
          }
        })
      );
    },
    [batchId, createBatch, uploadDocument]
  );

  const state = useMemo(() => ({ uploads, isUploading: isCreatingBatch || isUploading }), [uploads, isCreatingBatch, isUploading]);

  const ensureBatch = useCallback(async () => {
    if (batchId) {
      return batchId;
    }
    return await createBatch();
  }, [batchId, createBatch]);

  return {
    uploadFiles,
    uploads: state.uploads,
    isUploading: state.isUploading,
    batchId,
    ensureBatch
  };
};
