# AI Extraction Pipeline Overview

This note captures how the sample syllabus processors turn raw documents into structured assignment data and highlights ways to extend and improve the workflow.

## Pipeline in Context
- Documents are uploaded (PDF, DOCX, plain text), converted to raw text, and enriched with markdown tables where possible.
- The cleaned text is sent to domain-specific large language model (LLM) agents that extract course metadata, policies, and assignments.
- Post-processing normalizes dates, adds course identifiers, and returns JSON that can be written to Firestore or other data stores.

## Text Acquisition and Cleaning
- `sample/processing/syllabusProcessing.js` extracts text from PDF and DOCX uploads. PDF pages are processed concurrently with `pdfjs-dist`, basic table structure is rebuilt into markdown, and extraction statistics are tracked (lines 23-203).
- DOCX files are converted with `mammoth.extractRawText`, returning trimmed plain text plus character counts (lines 205-248).
- `assignmentsDeadlinesAgent.cleanSyllabusText` removes control characters, normalizes whitespace, and standardizes newlines before prompts go to the LLM (lines 427-440).
- `normalizeDate` in both Gemini and OpenAI flows canonicalizes dates into `YYYY-MM-DD`, defaulting the year when it is omitted (Gemini: lines 71-131, OpenAI agent: lines 441-477).

## OpenAI Orchestration Flow
`sample/processing/openaiProcessing.js` drives the main pipeline (`extractAssignmentsFromText`, lines 33-156):
1. **Course code** – `courseCodeAgent` (lines 4-78) uses a function-call schema to locate the course code and section, optionally consulting the uploaded file name.
2. **Assignments and grading** – `assignmentsAndDeadlinesAgent` (lines 1-571) sends an extensive instruction prompt that forces GPT-4.1 to return JSON containing assignment lists, grading system metadata, and confidence scores. The handler parses the structured response, sorts by due date, computes weights when grading totals are provided, and can fall back to heuristic extraction if the LLM fails (lines 583-760).
3. **Attendance and submission policies** – `attendancePolicyAgent` (lines 1-82) extracts condensed policy snippets and meeting logistics for quick display.
4. **Instructor, TA, office hours, extra credit** – `officeHoursTaAgent` (lines 1-123) returns personnel info and office-hour entries.

Each agent shares the OpenAI `chat.completions.create` interface with JSON schema function-calling enforced. Progress callbacks allow UI updates during sequential execution.

The orchestrator merges agent outputs into a single payload, ensuring assignments inherit the resolved course code and optional weights. Metadata includes the raw extraction and basic quality metrics.

## Gemini Alternative
- `sample/processing/geminiProcessing.js` provides a lighter-weight path when Google Generative AI is preferred. It initializes the Gemini client from a Firebase secret (lines 9-40), injects grading and schedule excerpts into one prompt (lines 133-194), parses the JSON response, normalizes dates, and sorts assignments (lines 201-235).
- The Gemini path focuses on assignments and course codes only; additional policy extraction currently exists only in the OpenAI agents.

## Applying the Pattern to New Information
To extract other pieces of structured data or support new document formats, follow the existing abstractions:
- **Add ingestion helpers** for new file types (HTML, images) alongside `extractTextFromPDF` and `extractTextFromDOCX`. Maintain the contract of returning `{ success, text, stats }` to keep the orchestrator agnostic.
- **Introduce a dedicated agent module** for each new data domain (e.g., grading rubrics, textbook lists). Mimic the structure in `sample/processing/agents`: define a JSON schema, craft a focused system prompt, and expose an async function that returns validated objects.
- **Share utilities**: re-use `cleanSyllabusText`, `normalizeDate`, and any upcoming parsing helpers so the LLM sees consistent input regardless of source.
- **Compose in the orchestrator**: import the new agent(s) in `openaiProcessing.js`, queue them within the sequential (or future parallel) flow, and merge their outputs into the final payload or metadata section.
- **Guardrails and validation**: after parsing, coerce numeric fields, ensure required keys exist, and add domain-specific normalization (e.g., map campus names, convert units). Consider returning field-level confidence scores to help downstream reviewers.
- **Configuration hooks**: expose model, temperature, and retry settings through environment variables so the same pipeline can target different LLM providers or optimization profiles per document type.

## Structural Understanding and Dynamic Data Models
- **Pre-analysis stage**: introduce a document profiler that inspects raw text (and detected markdown tables) to build a section map. Combine rule-based detectors (headings, numbering, TOC patterns) with a lightweight LLM call that labels each section with a semantic category (policies, grading, schedule, etc.).
- **Layout artifacts**: capture tables, lists, and definition blocks as first-class items. Extend `extractTablesFromText` to emit structured tables (arrays of headers/rows) rather than markdown-only strings so later steps can reason about columnar data.
- **Adaptive agent orchestration**: use the section map to decide which agents to run and what prompts to send. For example, trigger a “textbook agent” only when a `Resources` section exists, or specialize instructions when a table summarizing deliverables is detected.
- **Dynamic schema synthesis**: after section tagging, ask an LLM (or use templates) to propose candidate data models for that document (e.g., `CoursePolicies`, `LabSchedule`, `ProjectMilestones`). Have the model return JSON Schema fragments or typed interfaces that downstream code can register before extraction runs.
- **Incremental extraction loop**: once a schema is defined, run targeted extraction agents that populate each schema field. Persist both the schema definition and extracted results so future uploads of the same course can reuse or compare structures. The current `ExtractionAgentService` implementation (`apps/backend/app/services/extraction_agents.py`) projects schema fields from normalized tables with optional LLM refinement, emitting confidence-scored records plus source metadata for audit trails.
- **Validation and cataloging**: store generated schemas in a versioned catalog keyed by document fingerprints (hashes, course code, term). Add review tooling so humans can approve or refine schemas before they are reused.

## Improvement Opportunities
- **Fallback bug** – `extractFallbackAssignments` references `type` before it is declared when pushing fallback assignments, which will throw a `ReferenceError` (`sample/processing/agents/assignmentsDeadlinesAgent.js:695-707`). Move the `let type` declaration above the push or compute the type inline before using it.
- **Confidence averaging** – `_metadata.extractionStats.averageConfidence` divides by `assignments.length` without guarding the zero-assignment case, causing `NaN` when no assignments are found (`sample/processing/openaiProcessing.js:120-123`). Add a fallback to avoid breaking consumers.
- **Schema hardening** – The parsed JSON is trusted after `JSON.parse`, but there is no validation beyond optional fields. Introducing runtime validation (e.g., `zod`, manual checks) before computing weights would prevent malformed outputs from propagating.
- **Parallel agent execution** – Agents run sequentially; if latency becomes an issue, execute independent calls in parallel (course code vs. policies) and reconcile afterwards. This can cut total processing time by several seconds on longer syllabi.
- **Configurable date anchoring** – `normalizeDate` assumes future due dates belong to the next calendar year. Parameterizing the base academic year (or deriving it from the syllabus header) would avoid mis-dating historical or summer-term documents.
- **Telemetery usage** – `syllabusProcessing` gathers detailed extraction statistics that are currently unused. Persisting them with the processed record would help monitor OCR/table reconstruction accuracy and flag problematic uploads automatically.

## Carry-Forward Checklist
- Centralize new extractions as agent modules with clear JSON schemas.
- Reuse the existing text-cleaning and date-normalization helpers for consistent LLM inputs.
- Add post-parse validation and defensive coding around empty or malformed outputs.
- Address the noted bugs before rolling out to additional document types.
