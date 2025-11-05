// functions/openaiProcessing.js
const OpenAI = require("openai");
const path = require("path");
const {
  assignmentsAndDeadlinesAgent,
} = require("./agents/assignmentsDeadlinesAgent");
const { courseCodeAgent } = require("./agents/courseCodeSectionAgent");
const { attendancePolicyAgent } = require("./agents/attendancePolicyAgent");
const { officeHoursTaAgent } = require("./agents/officeHoursTaAgent");

if (process.env.NODE_ENV === "development" || process.env.NODE_ENV === "test") {
  console.log("Loading environment variables from .env file");
  console.log(process.env.NODE_ENV);
  require("dotenv").config({ path: path.resolve(__dirname, "../.env") });
}

function initializeOpenAI(providedApiKey) {
  // First try the provided API key (from Cloud Function secret)
  let apiKey = providedApiKey;

  // If not provided, try environment variable (local development)
  if (!apiKey && process.env.OPENAI_API_KEY) {
    apiKey = process.env.OPENAI_API_KEY;
  }

  if (!apiKey) {
    throw new Error("OpenAI API key not found in environment or secrets");
  }

  return new OpenAI({ apiKey });
}

async function extractAssignmentsFromText(
  text,
  apiKey,
  fileName = "",
  progressCallback = null
) {
  console.log("Starting extraction process:", {
    textLength: text.length,
  });

  const openai = initializeOpenAI(apiKey);

  try {
    // Run agents sequentially with progress updates
    console.log("Running agents sequentially with progress updates...");

    // Start at 60% (after upload and text extraction)
    let currentProgress = 60;
    const progressIncrement = 8; // 8% per agent (40% total for 5 agents)

    // 1. Course Code Agent (60% -> 68%)
    if (progressCallback) {
      progressCallback(65, "Finding course code and section...");
    }
    const courseCodeResult = await courseCodeAgent(text, openai, fileName);
    currentProgress += progressIncrement;

    // 2. Assignments Agent (68% -> 76%)
    if (progressCallback) {
      progressCallback(70, "Finding assignments and due dates...");
    }
    const assignments = await assignmentsAndDeadlinesAgent(text, openai);
    currentProgress += progressIncrement;

    // 3. Attendance Policy Agent (76% -> 84%)
    if (progressCallback) {
      progressCallback(75, "Extracting attendance policies...");
    }
    const attendancePolicyResult = await attendancePolicyAgent(text, openai);
    currentProgress += progressIncrement;

    // 4. Office Hours Agent (84% -> 92%)
    if (progressCallback) {
      progressCallback(80, "Finding office hours and instructor info...");
    }
    const officeHoursResult = await officeHoursTaAgent(text, openai);
    currentProgress += progressIncrement;

    // 5. Final processing (92% -> 100%)
    if (progressCallback) {
      progressCallback(85, "Finalizing your syllabus analysis...");
    }

    // Final progress update
    if (progressCallback) {
      progressCallback(100, "Processing complete!");
    }

    // Use the values returned directly from attendancePolicyAgent and officeHoursTaAgent
    const transformedResult = {
      success: true,
      courseCode: courseCodeResult.courseCode,
      section: courseCodeResult.section,
      attendancePolicy: attendancePolicyResult.attendancePolicy,
      submissionPolicy: attendancePolicyResult.submissionPolicy,
      classMeetingInfo: attendancePolicyResult.classMeetingInfo,
      instructorName: officeHoursResult.instructorName,
      instructorEmail: officeHoursResult.instructorEmail,
      taName: officeHoursResult.taName,
      taEmail: officeHoursResult.taEmail,
      officeHours: officeHoursResult.officeHours,
      extraCreditPolicy: officeHoursResult.extraCreditPolicy.policy,
      assignments: assignments.map(({ name, dueDate, type, weight }) => {
        const assignment = {
          name,
          dueDate,
          course: courseCodeResult.courseCode,
          type: type || "Assignment",
        };
        if (typeof weight === "number" && weight > 0) {
          assignment.weight = weight;
        }
        return assignment;
      }),
      _metadata: {
        rawExtraction: { courseCode: courseCodeResult.courseCode, assignments },
        extractionStats: {
          totalAssignments: assignments.length,
          averageConfidence:
            assignments.reduce((sum, a) => sum + a.confidence, 0) /
            assignments.length,
        },
      },
    };

    console.log("Transformed result:", transformedResult);
    return transformedResult;
  } catch (error) {
    // courseCode may not be defined if courseCodeAgent fails, so guard it
    const courseCode =
      typeof courseCodeResult !== "undefined" &&
      courseCodeResult &&
      courseCodeResult.courseCode
        ? courseCodeResult.courseCode
        : undefined;
    console.error("Extraction error:", {
      message: error.message,
      stack: error.stack,
      courseCode,
      errorType: error.constructor.name,
    });

    // Update progress on error
    if (progressCallback) {
      progressCallback(0, "Processing failed");
    }

    return {
      success: false,
      error: error.message,
      courseCode,
    };
  }
}

module.exports = { extractAssignmentsFromText };
