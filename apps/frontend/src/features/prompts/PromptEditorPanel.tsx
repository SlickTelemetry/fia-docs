import { useState, useEffect, useCallback } from "react";
import { apiClient } from "../../services/api";

interface AgentPrompt {
  id: string;
  prompt_type: string;
  name: string;
  description: string | null;
  prompt_text: string;
  is_active: boolean;
  version: number;
  created_at: string;
  updated_at: string;
}

interface PromptDefaults {
  defaults: Record<string, string>;
}

const PROMPT_TYPES = [
  {
    key: "summary",
    title: "Document Summary",
    description: "Generates concise summaries of uploaded documents",
    icon: "M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z",
  },
  {
    key: "table_normalizer",
    title: "Table Normalizer",
    description: "Converts tables to structured JSON format",
    icon: "M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z",
  },
  {
    key: "extraction",
    title: "Data Extraction",
    description: "Extracts data from documents into schemas",
    icon: "M4 7v10c0 2.21 3.582 4 8 4s8-1.79 8-4V7M4 7c0 2.21 3.582 4 8 4s8-1.79 8-4M4 7c0-2.21 3.582-4 8-4s8 1.79 8 4",
  },
];

interface PromptEditorPanelProps {
  className?: string;
}

export const PromptEditorPanel = ({ className = "" }: PromptEditorPanelProps) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [selectedType, setSelectedType] = useState("summary");
  const [prompts, setPrompts] = useState<Record<string, AgentPrompt>>({});
  const [defaults, setDefaults] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Form state
  const [formName, setFormName] = useState("");
  const [formDescription, setFormDescription] = useState("");
  const [formPromptText, setFormPromptText] = useState("");
  const [formIsActive, setFormIsActive] = useState(true);

  // Fetch prompts and defaults
  const fetchData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [promptsRes, defaultsRes] = await Promise.all([
        apiClient.get<{ prompts: AgentPrompt[] }>("/prompts"),
        apiClient.get<PromptDefaults>("/prompts/defaults"),
      ]);

      const promptMap: Record<string, AgentPrompt> = {};
      promptsRes.data.prompts.forEach((p) => {
        promptMap[p.prompt_type] = p;
      });
      setPrompts(promptMap);
      setDefaults(defaultsRes.data.defaults);
    } catch (err) {
      setError("Failed to load prompts");
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Load form data when type changes
  useEffect(() => {
    const customPrompt = prompts[selectedType];
    if (customPrompt) {
      setFormName(customPrompt.name);
      setFormDescription(customPrompt.description || "");
      setFormPromptText(customPrompt.prompt_text);
      setFormIsActive(customPrompt.is_active);
    } else {
      const typeInfo = PROMPT_TYPES.find((t) => t.key === selectedType);
      setFormName(typeInfo?.title || selectedType);
      setFormDescription("");
      setFormPromptText(defaults[selectedType] || "");
      setFormIsActive(true);
    }
  }, [selectedType, prompts, defaults]);

  // Load data on mount
  useEffect(() => {
    if (isExpanded) {
      fetchData();
    }
  }, [isExpanded, fetchData]);

  const handleSave = async () => {
    if (!formPromptText.trim()) {
      setError("Prompt text cannot be empty");
      return;
    }

    setIsSaving(true);
    setError(null);
    setSuccessMessage(null);

    try {
      await apiClient.post("/prompts", {
        prompt_type: selectedType,
        name: formName,
        description: formDescription || null,
        prompt_text: formPromptText,
        is_active: formIsActive,
      });
      setSuccessMessage("Prompt saved successfully");
      await fetchData();
    } catch (err) {
      setError("Failed to save prompt");
      console.error(err);
    } finally {
      setIsSaving(false);
    }
  };

  const handleReset = async () => {
    if (!confirm("Reset this prompt to the default? Your custom prompt will be deleted.")) {
      return;
    }

    setIsSaving(true);
    setError(null);
    setSuccessMessage(null);

    try {
      await apiClient.delete(`/prompts/${selectedType}`);
      setSuccessMessage("Prompt reset to default");
      await fetchData();
    } catch (err: unknown) {
      if ((err as { response?: { status: number } })?.response?.status === 404) {
        // No custom prompt exists, just refresh
        await fetchData();
      } else {
        setError("Failed to reset prompt");
        console.error(err);
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleCopyDefault = () => {
    setFormPromptText(defaults[selectedType] || "");
    setSuccessMessage("Default prompt copied to editor");
  };

  const customPrompt = prompts[selectedType];
  const isCustom = !!customPrompt;

  return (
    <div className={`rounded-lg border border-slate-800 bg-slate-900/40 ${className}`}>
      {/* Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="flex w-full items-center justify-between px-6 py-4 text-left hover:bg-slate-800/30"
      >
        <div className="flex items-center gap-3">
          <svg
            className="h-5 w-5 text-emerald-400"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 6V4m0 2a2 2 0 100 4m0-4a2 2 0 110 4m-6 8a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4m6 6v10m6-2a2 2 0 100-4m0 4a2 2 0 110-4m0 4v2m0-6V4"
            />
          </svg>
          <span className="font-medium">Configure AI Prompts</span>
        </div>
        <svg
          className={`h-5 w-5 text-slate-400 transition-transform ${isExpanded ? "rotate-180" : ""}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {/* Expanded content */}
      {isExpanded && (
        <div className="border-t border-slate-800 px-6 py-4">
          {isLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="h-8 w-8 animate-spin rounded-full border-2 border-emerald-500 border-t-transparent" />
            </div>
          ) : (
            <>
              {/* Prompt type selector */}
              <div className="mb-4 flex flex-wrap gap-2">
                {PROMPT_TYPES.map((type) => (
                  <button
                    key={type.key}
                    onClick={() => setSelectedType(type.key)}
                    className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition ${
                      selectedType === type.key
                        ? "bg-emerald-500/20 text-emerald-400"
                        : "bg-slate-800/40 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                    }`}
                  >
                    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={type.icon} />
                    </svg>
                    {type.title}
                  </button>
                ))}
              </div>

              {/* Status badge */}
              <div className="mb-4 flex items-center gap-3">
                <span className="text-lg font-medium">
                  {PROMPT_TYPES.find((t) => t.key === selectedType)?.title}
                </span>
                <span
                  className={`rounded px-2 py-0.5 text-xs ${
                    isCustom ? "bg-emerald-600 text-white" : "bg-slate-700 text-slate-300"
                  }`}
                >
                  {isCustom ? `Custom (v${customPrompt.version})` : "Default"}
                </span>
              </div>

              {/* Messages */}
              {error && (
                <div className="mb-4 rounded bg-red-500/10 px-4 py-2 text-sm text-red-400">{error}</div>
              )}
              {successMessage && (
                <div className="mb-4 rounded bg-emerald-500/10 px-4 py-2 text-sm text-emerald-400">
                  {successMessage}
                </div>
              )}

              {/* Form */}
              <div className="space-y-4">
                <div>
                  <label className="mb-1 block text-sm text-slate-400">Prompt Name</label>
                  <input
                    type="text"
                    value={formName}
                    onChange={(e) => setFormName(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-800/60 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    placeholder="e.g., FIA Document Summarizer"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-sm text-slate-400">Description (optional)</label>
                  <input
                    type="text"
                    value={formDescription}
                    onChange={(e) => setFormDescription(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-slate-800/60 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                    placeholder="Brief description of what this prompt does"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-sm text-slate-400">System Prompt</label>
                  <textarea
                    value={formPromptText}
                    onChange={(e) => setFormPromptText(e.target.value)}
                    rows={12}
                    className="w-full rounded border border-slate-700 bg-slate-800/60 px-3 py-2 font-mono text-sm focus:border-emerald-500 focus:outline-none"
                    placeholder="Enter the system prompt for this agent..."
                  />
                </div>

                <div className="flex items-center gap-3">
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={formIsActive}
                      onChange={(e) => setFormIsActive(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-600 bg-slate-800 text-emerald-500 focus:ring-emerald-500"
                    />
                    <span className="text-sm">Active</span>
                  </label>
                  <span className="text-xs text-slate-500">
                    When active, this prompt will be used instead of the default
                  </span>
                </div>
              </div>

              {/* Actions */}
              <div className="mt-6 flex flex-wrap gap-3">
                <button
                  onClick={handleSave}
                  disabled={isSaving}
                  className="flex items-center gap-2 rounded bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
                >
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4"
                    />
                  </svg>
                  {isSaving ? "Saving..." : "Save Prompt"}
                </button>

                <button
                  onClick={handleCopyDefault}
                  className="flex items-center gap-2 rounded border border-slate-700 px-4 py-2 text-sm text-slate-400 hover:border-slate-600 hover:text-slate-200"
                >
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"
                    />
                  </svg>
                  Copy Default
                </button>

                {isCustom && (
                  <button
                    onClick={handleReset}
                    disabled={isSaving}
                    className="flex items-center gap-2 rounded border border-orange-500/50 px-4 py-2 text-sm text-orange-400 hover:bg-orange-500/10 disabled:opacity-50"
                  >
                    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
                      />
                    </svg>
                    Reset to Default
                  </button>
                )}
              </div>

              {/* Help section */}
              <details className="mt-6">
                <summary className="cursor-pointer text-sm text-slate-400 hover:text-slate-200">
                  Prompt Tips
                </summary>
                <div className="mt-3 rounded bg-slate-800/40 p-4 text-sm text-slate-400">
                  <p className="mb-2 font-medium text-slate-300">Tips for writing effective prompts:</p>
                  <ul className="list-inside list-disc space-y-1">
                    <li>Be specific about the document types and expected output format</li>
                    <li>Include examples of the JSON structure you expect</li>
                    <li>Use domain terminology relevant to your documents (e.g., FIA regulations)</li>
                    <li>Set clear constraints on response length and format</li>
                    <li>Test incrementally - make small changes and verify results</li>
                  </ul>
                  <p className="mt-3 font-medium text-slate-300">Available input fields:</p>
                  <ul className="list-inside list-disc space-y-1">
                    <li><code className="text-emerald-400">filename</code> - Document name</li>
                    <li><code className="text-emerald-400">word_count</code> - Total words</li>
                    <li><code className="text-emerald-400">excerpt</code> - Text sample from the document</li>
                    <li><code className="text-emerald-400">detected_headers</code> - Section titles found</li>
                    <li><code className="text-emerald-400">table_count</code> - Number of tables</li>
                    <li><code className="text-emerald-400">detected_entities</code> - Named entities</li>
                    <li><code className="text-emerald-400">detected_dates</code> - Dates found</li>
                    <li><code className="text-emerald-400">has_penalty_language</code> - Penalty-related content</li>
                  </ul>
                </div>
              </details>
            </>
          )}
        </div>
      )}
    </div>
  );
};
