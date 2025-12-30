import { useCallback } from "react";
import { useUploadDocuments } from "./features/uploads/useUploadDocuments";
import { ProgressTimeline } from "./features/progress/ProgressTimeline";
import { RecentActivitySidebar } from "./features/progress/RecentActivitySidebar";
import { PromptEditorPanel } from "./features/prompts/PromptEditorPanel";
import { SchemaPanel } from "./features/schemas/SchemaPanel";
import { ServerDocsSidebar } from "./features/serverDocs/ServerDocsSidebar";
import { DocumentSummariesPanel } from "./features/documents/DocumentSummariesPanel";

export const App = () => {
  const {
    batchId,
    uploadFiles,
    uploads,
    isUploading,
    ensureBatch,
  } = useUploadDocuments();

  const ensureBatchAndTrack = useCallback(async () => {
    return await ensureBatch();
  }, [ensureBatch]);

  const handleFileChange = useCallback(
    (event: React.ChangeEvent<HTMLInputElement>) => {
      if (!event.target.files?.length) return;
      uploadFiles(Array.from(event.target.files));
    },
    [uploadFiles]
  );

  return (
    <main className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-700 bg-slate-900/40 px-6 py-4">
        <h1 className="text-2xl font-semibold">AI Document Intelligence</h1>
        <p className="text-sm text-slate-400">
          Upload text-based documents, analyze structure, and generate extraction schemas.
        </p>
      </header>
      <section className="mx-auto flex w-full flex-1 flex-col gap-6 px-6 py-8 lg:px-8">
        <div className="flex flex-1  h-full flex-col gap-6 lg:grid lg:grid-cols-[18rem,minmax(0,1fr),18rem] lg:items-start xl:grid-cols-[20rem,minmax(0,1fr),20rem]">
          <ServerDocsSidebar
            batchId={batchId}
            ensureBatch={ensureBatchAndTrack}
            className="lg:self-start"
          />
          <div className="flex min-h-0 flex-col gap-8">
            <div className="rounded-lg border border-slate-800 bg-slate-900/40 p-6">
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-slate-700 bg-slate-900/40 p-8 text-center hover:border-emerald-500 hover:bg-slate-900/70">
                <span className="text-lg font-medium">
                  Drag &amp; drop files here or click to select
                </span>
                <span className="mt-2 text-sm text-slate-400">
                  Supported: PDF, DOCX, TXT, HTML, Markdown. Max 10 files per batch.
                </span>
                <input
                  type="file"
                  className="hidden"
                  multiple
                  onChange={handleFileChange}
                  accept=".pdf,.docx,.txt,.html,.md"
                  disabled={isUploading}
                />
              </label>
            </div>
            <DocumentSummariesPanel batchId={batchId} className="min-h-0" />
            <ProgressTimeline batchId={batchId} uploads={uploads} className="min-h-0" />
            <SchemaPanel batchId={batchId} />
            <PromptEditorPanel />
          </div>
          <RecentActivitySidebar batchId={batchId} className="lg:self-start" />
        </div>
      </section>
    </main>
  );
};
