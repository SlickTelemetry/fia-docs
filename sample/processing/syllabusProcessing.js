// functions/syllabusProcessing.js
const functions = require("firebase-functions/v2");
const admin = require("firebase-admin");
const pdfjsLib = require("pdfjs-dist/legacy/build/pdf.js");
const fetch = require("node-fetch");
const { JSDOM } = require("jsdom");
const path = require("path");
const mammoth = require("mammoth");

// Initialize admin if not already initialized
if (!admin.apps.length) {
  admin.initializeApp();
}

const db = admin.firestore();
const storage = admin.storage();

// Configure pdf.js
pdfjsLib.GlobalWorkerOptions.workerSrc = require.resolve(
  "pdfjs-dist/legacy/build/pdf.worker.js"
);

async function extractTextFromPDF(pdfBuffer) {
  let extractionStats = {
    totalPages: 0,
    pagesProcessed: 0,
    charactersExtracted: 0,
    processingTimePerPage: [],
    errors: [],
    tablesExtracted: 0,
    ocrUsed: false, // will always be false now
  };

  // Helper for concurrency limit
  async function mapWithConcurrencyLimit(items, limit, asyncFn) {
    const results = [];
    let i = 0;
    async function next() {
      if (i >= items.length) return;
      const cur = i++;
      try {
        results[cur] = await asyncFn(items[cur], cur);
      } catch (e) {
        results[cur] = { error: e };
      }
      return next();
    }
    const workers = Array.from({ length: limit }, next);
    await Promise.all(workers);
    return results;
  }

  // Helper: Try to reconstruct tables from text
  function extractTablesFromText(text) {
    const lines = text.split(/\r?\n/);
    const tables = [];
    let currentTable = [];
    let inTable = false;
    // A line is considered a table row if it has 2+ columns (separated by 2+ spaces, tabs, or pipes)
    const isTableRow = (line) => {
      // At least 2 columns separated by 2+ spaces, tab, or pipe
      return (
        (line.match(/\s{2,}/g) && line.split(/\s{2,}/).length > 1) ||
        (line.match(/\t/g) && line.split(/\t/).length > 1) ||
        (line.match(/\|/g) && line.split(/\|/).length > 2)
      );
    };
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (isTableRow(line)) {
        currentTable.push(line);
        inTable = true;
      } else {
        if (inTable && currentTable.length > 1) {
          tables.push([...currentTable]);
        }
        currentTable = [];
        inTable = false;
      }
    }
    if (inTable && currentTable.length > 1) {
      tables.push([...currentTable]);
    }
    // Convert tables to Markdown
    const markdownTables = tables
      .map((tableRows) => {
        // Try to guess delimiter
        let delimiter = "  ";
        if (tableRows[0].includes("|")) delimiter = "|";
        else if (tableRows[0].includes("\t")) delimiter = "\t";
        // Split rows into cells
        const splitRow = (row) =>
          row
            .split(delimiter)
            .map((cell) => cell.trim())
            .filter(Boolean);
        const rows = tableRows.map(splitRow);
        if (rows.length < 2) return null;
        // Markdown table: header, separator, rows
        const header = rows[0];
        const separator = header.map(() => "---");
        const body = rows.slice(1);
        return (
          "\n---\nExtracted Table (JS):\n" +
          "| " +
          header.join(" | ") +
          " |\n" +
          "| " +
          separator.join(" | ") +
          " |\n" +
          body.map((r) => "| " + r.join(" | ") + " |").join("\n")
        );
      })
      .filter(Boolean);
    return markdownTables;
  }

  try {
    // Only log essential info
    console.log("Starting PDF extraction...", {
      bufferSize: pdfBuffer.length,
      timestamp: new Date().toISOString(),
    });

    // Convert Buffer to Uint8Array
    const uint8Array = new Uint8Array(pdfBuffer.buffer || pdfBuffer);

    const loadingTask = pdfjsLib.getDocument({
      data: uint8Array,
      useWorkerFetch: false,
      disableFontFace: true,
      useSystemFonts: false,
      verbosity: 1,
      standardFontDataUrl: path.join(
        require.resolve("pdfjs-dist/package.json"),
        "../standard_fonts/"
      ),
    });

    const pdf = await loadingTask.promise;
    extractionStats.totalPages = pdf.numPages;

    // Prepare array for page text
    const pageTexts = new Array(pdf.numPages);
    const pageStats = new Array(pdf.numPages);
    const concurrencyLimit = 4; // Tune as needed

    await mapWithConcurrencyLimit(
      Array.from({ length: pdf.numPages }, (_, idx) => idx + 1),
      concurrencyLimit,
      async (pageNum, idx) => {
        const pageStartTime = Date.now();
        try {
          const page = await pdf.getPage(pageNum);
          const textContent = await page.getTextContent();
          const pageText = textContent.items
            .map((item) => item.str)
            .join(" ")
            .replace(/\s+/g, " ");
          pageTexts[idx] = pageText;
          pageStats[idx] = {
            length: pageText.length,
            time: Date.now() - pageStartTime,
          };
          extractionStats.pagesProcessed++;
          extractionStats.charactersExtracted += pageText.length;
          extractionStats.processingTimePerPage.push(pageStats[idx].time);
          page.cleanup();
        } catch (pageError) {
          console.error(`Error on page ${pageNum}:`, pageError);
          extractionStats.errors.push({
            page: pageNum,
            error: pageError.message,
          });
          pageTexts[idx] = "";
        }
      }
    );

    let fullText = pageTexts.join("\n");

    // --- Table Extraction (Pure JS) ---
    const tablesMarkdown = extractTablesFromText(fullText);
    if (tablesMarkdown.length > 0) {
      extractionStats.tablesExtracted = tablesMarkdown.length;
      fullText += "\n" + tablesMarkdown.join("\n");
    }

    console.log("Extraction completed:", {
      totalPages: extractionStats.totalPages,
      pagesProcessed: extractionStats.pagesProcessed,
      charactersExtracted: extractionStats.charactersExtracted,
      tablesExtracted: extractionStats.tablesExtracted,
      ocrUsed: extractionStats.ocrUsed,
      errors: extractionStats.errors.length,
    });

    return {
      success: true,
      text: fullText.trim(),
      stats: extractionStats,
    };
  } catch (error) {
    console.error("PDF extraction error:", {
      message: error.message,
      stack: error.stack,
      name: error.name,
    });

    return {
      success: false,
      error: error.message,
      debugInfo: {
        errorType: error.name,
        errorStack: error.stack,
        bufferType: pdfBuffer.constructor.name,
      },
    };
  }
}

async function extractTextFromDOCX(docxBuffer) {
  let extractionStats = {
    charactersExtracted: 0,
    errors: [],
  };
  try {
    const result = await mammoth.extractRawText({ buffer: docxBuffer });
    const text = result.value || "";
    extractionStats.charactersExtracted = text.length;
    return {
      success: true,
      text: text.trim(),
      stats: extractionStats,
    };
  } catch (error) {
    extractionStats.errors.push(error.message);
    return {
      success: false,
      error: error.message,
      debugInfo: {
        errorType: error.name,
        errorStack: error.stack,
        bufferType: docxBuffer.constructor.name,
      },
    };
  }
}

module.exports = { extractTextFromPDF, extractTextFromDOCX };
