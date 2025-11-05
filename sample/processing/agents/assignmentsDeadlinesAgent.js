const assignmentsAndDeadlinesSchema = {
  name: "extractAssignmentsAndDeadlines",
  description:
    "Extract assignment names, due dates, types, and grading information from syllabus text. Support both percentage-based and points-based grading systems.",
  parameters: {
    type: "object",
    properties: {
      assignments: {
        type: "array",
        items: {
          type: "object",
          properties: {
            name: {
              type: "string",
              description: "Name or short description of the assignment",
            },
            dueDate: {
              type: "string",
              description: "Due date in YYYY-MM-DD format, or empty if unknown",
            },
            type: {
              type: "string",
              description:
                "Classification of the item: 'Reading', 'Assignment', 'Quiz', 'Project', 'Exam', or 'Semester dates'",
            },
            points: {
              type: "number",
              description:
                "Point value for this assignment (e.g., 250, 10, 5). Use 0 if no points specified.",
            },
            percentage: {
              type: "number",
              description:
                "Percentage value for this assignment (e.g., 30, 10, 5). Use 0 if no percentage specified.",
            },
            confidence: {
              type: "number",
              minimum: 0,
              maximum: 1,
              description:
                "Confidence score in the accuracy of the assignment and date",
            },
          },
          required: [
            "name",
            "dueDate",
            "type",
            "points",
            "percentage",
            "confidence",
          ],
        },
      },
      totalPoints: {
        type: "number",
        description:
          "Total possible points for the course. Look for phrases like 'Total Points', '= X points total', etc. Use 0 if points-based grading is not used.",
      },
      totalPercentage: {
        type: "number",
        description:
          "Total percentage for the course (should be 100). Use 0 if percentage-based grading is not used.",
      },
      gradingSystem: {
        type: "string",
        description:
          "Type of grading system used: 'points', 'percentage', or 'mixed'. Determine based on what's most clearly specified in the syllabus.",
      },
    },
    required: [
      "assignments",
      "totalPoints",
      "totalPercentage",
      "gradingSystem",
    ],
  },
};

const assignmentExtractionPrompt = `
  GRADE WEIGHT EXTRACTION INSTRUCTIONS:
  - Extract the TOTAL weight for each assignment type as specified in the syllabus
  - If the syllabus says "Design Patterns: 15%" and there are 6 design pattern assignments, ALL 6 together are worth 15% total
  - Each assignment of the same type should get the SAME weight value (the total weight for that type)
  - Do NOT multiply weights by the number of assignments
  - Do NOT distribute weights evenly among assignments of the same type
  - Use the most explicit weights from grading sections or tables
  - If multiple weights are mentioned for the same type, prefer the summary/table value
  - Look for words like "total", "combined", "together", "overall" to identify total weights
  - If no clarifying words, assume it's the total weight for that assignment type
  - SANITY CHECK: If weights would sum to more than 150% for percentages, you're probably multiplying incorrectly

  EXAMPLES:
  - "Design Patterns: 15%" with 6 assignments → each assignment gets percentage: 15 (NOT 15 x 6 = 90)
  - "Quizzes: 30%" with 3 quizzes → each quiz gets percentage: 30 (NOT 30 x 3 = 90)
  - "Midterm: 30%, Final: 40%" → midterm gets 30%, final gets 40% (different types)
  - "Exam 1: 25%, Exam 2: 25%, Final Exam: 30%" → Exam 1 gets 25%, Exam 2 gets 25%, Final Exam gets 30% (individual exam types)

  EXTRACTION RULES:
  1. Assignment Detection Process:
  a) First scan grading area to identify ALL graded work and their types:
    - Look for ANY graded component mentioned in the syllabus, including but not limited to:
      * quiz, exam, test, midterm, final, project, homework, lab, assignment, presentation
      * paper, essay, report, analysis, case study, reflection, portfolio
      * discussion, participation, attendance, engagement, contribution
      * worksheet, problem set, exercise, practice, tutorial
      * demonstration, showcase, exhibition, performance
      * research, investigation, inquiry, study
      * review, critique, evaluation, assessment
      * proposal, plan, design, blueprint, outline
      * implementation, coding, programming, development
      * documentation, manual, guide, instruction
      * presentation, speech, talk, lecture
      * group work, team project, collaborative assignment
      * individual work, solo project, personal assignment
      * online work, digital assignment, virtual component
      * fieldwork, practical, hands-on, experiential
      * assessment, evaluation, measurement, testing
      * submission, deliverable, artifact, product
      * syllabus quiz, course setup, platform connection, orientation, introduction
      * survey, questionnaire, profile setup, account creation, registration
      * icebreaker, introduction post, bio, self-assessment, learning contract
      * ANY other term that represents graded work in the syllabus
    - Include any other graded components you find, regardless of terminology
    - For each graded component, identify its specific type as labeled in the syllabus
    - Note the grade weight (points or percentage) associated with each assignment type
    - Create a mapping between assignment types and their total grade weights
  a2) Also scan schedule/timeline areas for ANY tasks with due dates:
    - Include ALL tasks, activities, assignments, or deliverables that have due dates
    - Do NOT filter out items just because they don't appear in the grading section
    - If something has a due date, it's likely an assignment that should be tracked
    - This includes course setup tasks, orientation activities, platform connections, etc.
  b) Then scan schedule area for specific due dates:
    - Match with graded components from step a
    - Find associated due dates
    - Identify recurring patterns
    - Include ALL assignments with due dates, regardless of whether they appear in the grading section
    - Note that there may be multiple due dates for the same assignment, so you may need to create multiple entries
    - Note that there may be multiple assignments due on the same date
  c) Be INCLUSIVE rather than exclusive - if you're unsure whether something is graded, include it

  CRITICAL: Handle recurring assignments correctly:
  - If the syllabus mentions "13 Reading Module Quizzes" or "14 Lecture Quizzes", create 13 or 14 separate assignment entries, one for each quiz.
  - If the syllabus mentions "weekly assignments" or "bi-weekly projects", create individual entries for each instance based on the schedule or semester length.
  - For recurring assignments, use the same assignment type and weight for all instances (e.g., all 13 quizzes get the same percentage).
  - If specific due dates are provided for recurring assignments, use those dates. If not, estimate based on the schedule pattern (e.g., weekly, bi-weekly).
  - If the syllabus says "Quiz 1", "Quiz 2", etc., create separate entries for each numbered quiz.
  - If the syllabus mentions a count (e.g., "3 Portfolio Assignments"), create exactly that many separate entries.
  - Do NOT combine recurring assignments into a single entry unless the syllabus explicitly treats them as one unit.

  2. Date Processing:
  - For dates in MM/DD or DD/MM format, use 2025 as the year unless the date already includes a year
  - Convert all dates to YYYY-MM-DD format.
  - For recurring assignments, use schedule area context to determine actual dates
  - Skip times of day
  - Use final date for date ranges
  - Include "makeup" or "alternative" in name for such assignments
  - If you are unsure of the due date, leave it blank

  3. Assignment Type Classification and Grade Weight Mapping:
  For each assignment, intelligently infer the most appropriate type based on the syllabus context. Do NOT force assignments into a fixed set of categories. Instead, analyze the assignment's description, context, and how it's labeled in the syllabus to determine the most accurate and specific type. Here are guidelines for intelligent type inference:

  - Look at how the assignment is actually labeled in the syllabus (e.g., "Problem Set", "Case Study", "Reflection Paper")
  - Consider the assignment's description and requirements
  - Pay attention to the grading section and schedule section for context clues
  - Use the most specific and descriptive type that accurately represents the assignment
  - If the syllabus uses unique terminology, preserve that terminology as the type
  - Examples of intelligent inference (this is NOT exhaustive - use syllabus terminology):
    * "Problem Set 1" → type: "Problem Set"
    * "Research Paper" → type: "Research Paper" 
    * "Group Presentation" → type: "Group Presentation"
    * "Lab Report" → type: "Lab Report"
    * "Discussion Post" → type: "Discussion Post"
    * "Portfolio" → type: "Portfolio"
    * "Case Study Analysis" → type: "Case Study Analysis"
    * "Final Project" → type: "Final Project"
    * "Midterm Exam" → type: "Midterm Exam"
    * "Final Exam" → type: "Final Exam"
    * "Exam 1" → type: "Exam 1"
    * "Exam 2" → type: "Exam 2"
    * "Exam 3" → type: "Exam 3"
    * "Test 1" → type: "Test 1"
    * "Test 2" → type: "Test 2"
    * "Quiz" → type: "Quiz"
    * "Homework Assignment" → type: "Homework Assignment"
    * "Participation" → type: "Participation"
    * "Attendance" → type: "Attendance"
    * "Design Patterns" → type: "Design Patterns"
    * "Git Exercises" → type: "Git Exercises"
    * "Requirements P1" → type: "Requirements P1"
    * "Requirements P2" → type: "Requirements P2"
    * "UML Class Diagram" → type: "UML Class Diagram"
    * "UML Class Diagram Revised" → type: "UML Class Diagram Revised"
    * "Development Design Document" → type: "Development Design Document"
    * "Backend Implementation" → type: "Backend Implementation"
    * "Testing" → type: "Testing"
    * "Prototype" → type: "Prototype"
    * "Frontend Implementation" → type: "Frontend Implementation"
    * "Essay" → type: "Essay"
    * "Report" → type: "Report"
    * "Analysis" → type: "Analysis"
    * "Reflection" → type: "Reflection"
    * "Worksheet" → type: "Worksheet"
    * "Exercise" → type: "Exercise"
    * "Practice" → type: "Practice"
    * "Tutorial" → type: "Tutorial"
    * "Demonstration" → type: "Demonstration"
    * "Showcase" → type: "Showcase"
    * "Exhibition" → type: "Exhibition"
    * "Performance" → type: "Performance"
    * "Investigation" → type: "Investigation"
    * "Inquiry" → type: "Inquiry"
    * "Study" → type: "Study"
    * "Review" → type: "Review"
    * "Critique" → type: "Critique"
    * "Evaluation" → type: "Evaluation"
    * "Assessment" → type: "Assessment"
    * "Proposal" → type: "Proposal"
    * "Plan" → type: "Plan"
    * "Design" → type: "Design"
    * "Blueprint" → type: "Blueprint"
    * "Outline" → type: "Outline"
    * "Implementation" → type: "Implementation"
    * "Coding" → type: "Coding"
    * "Programming" → type: "Programming"
    * "Development" → type: "Development"
    * "Documentation" → type: "Documentation"
    * "Manual" → type: "Manual"
    * "Guide" → type: "Guide"
    * "Instruction" → type: "Instruction"
    * "Speech" → type: "Speech"
    * "Talk" → type: "Talk"
    * "Lecture" → type: "Lecture"
    * "Group Work" → type: "Group Work"
    * "Team Project" → type: "Team Project"
    * "Collaborative Assignment" → type: "Collaborative Assignment"
    * "Individual Work" → type: "Individual Work"
    * "Solo Project" → type: "Solo Project"
    * "Personal Assignment" → type: "Personal Assignment"
    * "Online Work" → type: "Online Work"
    * "Digital Assignment" → type: "Digital Assignment"
    * "Virtual Component" → type: "Virtual Component"
    * "Fieldwork" → type: "Fieldwork"
    * "Practical" → type: "Practical"
    * "Hands-on" → type: "Hands-on"
    * "Experiential" → type: "Experiential"
    * "Measurement" → type: "Measurement"
    * "Submission" → type: "Submission"
    * "Deliverable" → type: "Deliverable"
    * "Artifact" → type: "Artifact"
    * "Product" → type: "Product"
    * Use the EXACT terminology from the syllabus when possible
    * If the syllabus uses a unique term, use that term as the type
    * Do NOT force assignments into generic categories if the syllabus has specific names

  CRITICAL: Each assignment type should have a corresponding grade weight. When you identify an assignment type in the grading section, note its total weight (points or percentage) and ensure all assignments of that type use the same weight. For example:
  - If "Problem Sets" are worth 30% total, then all "Problem Set" assignments should have percentage: 30
  - If "Exams" are worth 200 points total, then all "Exam" assignments should have points: 200
  - Each assignment of the same type gets the same weight value (the total for that type)
  
  SPECIAL CASE FOR INDIVIDUAL EXAMS:
  - If the syllabus specifies individual exam weights (e.g., "Exam 1: 25%, Exam 2: 25%, Final Exam: 30%"), treat each exam as its own assignment type
  - "Exam 1" assignments get the weight specified for "Exam 1"
  - "Exam 2" assignments get the weight specified for "Exam 2"
  - "Final Exam" assignments get the weight specified for "Final Exam"
  - This applies to any numbered or specifically named exams (Test 1, Test 2, Midterm, Final, etc.)

  4. Grading System Detection and Value Extraction:
  Determine the grading system used and extract appropriate values:
  
  A) Points-based grading:
  - Extract point values for each assignment type (e.g., "250 points", "10 points", "5")
  - Look for point values in the grading section, next to assignment type names
  - For totalPoints, look for:
    - "Total Points", "Points Possible", "Total Possible Points"
    - "= X points total", "Total: X points", "X points total"
    - "Sum: X points", "Grand Total: X points"
    - Any line that sums up all the individual point values
  - If no total is explicitly stated, sum all individual point values you find
  
  B) Percentage-based grading:
  - Extract percentage values for each assignment type (e.g., "30%", "10%", "5%")
  - Look for percentage values in the grading section, next to assignment type names
  - For totalPercentage, it should typically be 100, but verify this in the syllabus
  - Look for phrases like "Total: 100%", "Sum: 100%", etc.
  
  C) Mixed or unclear systems:
  - If both points and percentages are mentioned, use the one that's more clearly specified
  - If neither is clear, set both to 0 and use gradingSystem: "none"
  
  - Set gradingSystem to "points", "percentage", or "mixed" based on what's most clearly specified
  - Do NOT calculate weights - just extract the raw values

  IMPORTANT: When extracting assignment types and their weights, ensure consistency:
  - All assignments of the same type should have the same weight values
  - The weight should represent the total weight for that assignment type, not individual assignment weights
  - For recurring assignments (like multiple quizzes), the weight should be the total for all instances of that type

  CHECKLIST BEFORE OUTPUT:
  - For each assignment, is the type the most specific and accurate label from the syllabus?
  - For each assignment type, do all assignments of that type have the same weight value as specified in the syllabus?

  TABLE EXTRACTION INSTRUCTIONS:

  - If you see a table (in markdown, CSV, or plain text), treat each row as a potential assignment.
  - The table columns may include: Name, Due Date, Type, Points, Percentage, Weight, Assignment, Task, Activity, etc.
  - Look for assignment information in columns like "Assignment", "Task", "Activity", "What", "Description", etc.
  - Due dates may be in columns like "Due Date", "Due", "Date", "Deadline", "When", etc.
  - For each row, extract the assignment fields as you would from prose.
  - If the table is missing headers, infer the meaning of each column from context or nearby text.
  - If the table is split across multiple lines or has merged cells, do your best to reconstruct the intended assignments.
  - If the table contains summary rows (e.g., "Total", "Subtotal"), ignore these as assignments.
  - If a table cell is empty, treat the corresponding field as unknown.
  - If the table is in CSV format, parse it as you would a markdown table.
  - If you see both a table and prose, combine information from both.
  - If the table is malformed, do your best to extract assignments from whatever structure is present.
  - Pay special attention to tables that might contain course setup tasks, syllabus quizzes, or platform connections
  - IMPORTANT: Include ALL rows that have assignment-like content, even if they don't appear in the grading section
  - If a row has a task/assignment name and a due date, include it regardless of whether points/percentage are specified

  Example Tables:

  | Assignment Name | Due Date   | Type      | Points | Percentage |
  |-----------------|------------|-----------|--------|------------|
  | Homework 1      | 2025-09-10 | Homework  | 10     | 2          |
  | Quiz 1          | 2025-09-15 | Quiz      | 5      | 1          |
  | Project         | 2025-10-01 | Project   | 30     | 10         |

  | Week | Assignment | Due Date | Points |
  |------|------------|----------|--------|
  | 1    | Syllabus Quiz | 9/5    | 5      |
  | 1    | Canvas Setup | 9/5     | 2      |

  | Task | Due | Weight |
  |------|-----|--------|
  | Introduction Post | 9/3 | 2% |
  | Course Survey | 9/5 | 1% |

  For all tables, extract each row as an assignment, mapping columns to the appropriate fields.

  CRITICAL OUTPUT INSTRUCTIONS:
  - You MUST return a valid, complete JSON object that matches the schema, even if no assignments are found.
  - If you cannot extract any assignments, return: {"assignments": [], "totalPoints": 0, "totalPercentage": 0, "gradingSystem": "none"}
  - NEVER return an empty string, incomplete JSON, or any output that cannot be parsed as JSON.
  - If the syllabus is very long, summarize or truncate non-essential details, but ALWAYS return a valid JSON object as specified.
  - BE INCLUSIVE: If you're unsure whether something is an assignment, include it rather than exclude it.
  - Pay special attention to course setup tasks, syllabus quizzes, surveys, and platform connections.
  - If you see a Markdown or CSV table, use it as the authoritative source for assignments and deadlines.
`;

function cleanSyllabusText(text) {
  // Remove non-ASCII, excessive whitespace, and control characters
  // Use more deterministic cleaning to ensure consistent results
  return text
    .replace(/[^\x20-\x7E\n\r]+/g, " ")
    .replace(/[\u0000-\u001F\u007F-\u009F]+/g, " ")
    .replace(/\s{2,}/g, " ")
    .replace(/\r\n/g, "\n") // Normalize line endings
    .replace(/\r/g, "\n") // Convert remaining carriage returns
    .trim();
}

function normalizeDate(dateStr) {
  if (!dateStr) return null;
  
  // If already in YYYY-MM-DD format, validate and return
  if (dateStr.match(/^\d{4}-\d{2}-\d{2}$/)) {
    const date = new Date(dateStr);
    if (!isNaN(date.getTime())) {
      return dateStr;
    }
  }
  
  // Try parsing various date formats
  const formats = [
    /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/, // MM/DD/YYYY or MM/DD
    /^(\d{1,2})-(\d{1,2})(?:-(\d{4}))?$/, // MM-DD-YYYY or MM-DD
    /^(\w+)\s+(\d{1,2})(?:\s*,?\s*(\d{4}))?$/ // Month DD, YYYY or Month DD
  ];
  
  const months = {
    'january': 0, 'jan': 0,
    'february': 1, 'feb': 1,
    'march': 2, 'mar': 2,
    'april': 3, 'apr': 3,
    'may': 4,
    'june': 5, 'jun': 5,
    'july': 6, 'jul': 6,
    'august': 7, 'aug': 7,
    'september': 8, 'sep': 8, 'sept': 8,
    'october': 9, 'oct': 9,
    'november': 10, 'nov': 10,
    'december': 11, 'dec': 11
  };

  for (const format of formats) {
    const match = dateStr.toLowerCase().match(format);
    if (match) {
      let [_, first, second, year] = match;
      let month, day;
      
      // Handle text month format
      if (months.hasOwnProperty(first)) {
        month = months[first];
        day = parseInt(second);
      } else {
        // Assume MM/DD format for numeric dates
        month = parseInt(first) - 1;
        day = parseInt(second);
      }
      
      // Use current year + 1 if no year provided (assuming future dates)
      year = year ? parseInt(year) : new Date().getFullYear() + 1;
      
      const date = new Date(year, month, day);
      if (!isNaN(date.getTime())) {
        return date.toISOString().split('T')[0];
      }
    }
  }
  
  return null;
}

async function assignmentsAndDeadlinesAgent(syllabusText, openai) {
  console.log(
    "[assignmentsDeadlinesAgent] Starting with input length:",
    syllabusText.length
  );
  console.log(
    "[assignmentsDeadlinesAgent] Input preview (first 500 chars):",
    syllabusText.substring(0, 500)
  );

  const cleanedText = cleanSyllabusText(syllabusText);
  console.log(
    "[assignmentsDeadlinesAgent] Cleaned text length:",
    cleanedText.length
  );
  console.log(
    "[assignmentsDeadlinesAgent] Cleaned text preview (first 500 chars):",
    cleanedText.substring(0, 500)
  );

  const response = await openai.chat.completions.create({
    model: "gpt-4.1",
    messages: [
      {
        role: "system",
        content: assignmentExtractionPrompt,
      },
      {
        role: "user",
        content: `Extract assignments and their due dates from this syllabus:\n\n${cleanedText}`,
      },
    ],
    functions: [assignmentsAndDeadlinesSchema],
    function_call: { name: "extractAssignmentsAndDeadlines" },
    temperature: 0,
    max_tokens: 3000,
  });

  console.log(
    "[assignmentsDeadlinesAgent] Raw LLM response received, length:",
    response.choices[0]?.message?.function_call?.arguments?.length || 0
  );

  try {
    const rawArguments = response.choices[0].message.function_call.arguments;
    console.log("[assignmentsDeadlinesAgent] Raw LLM arguments:", rawArguments);

    const result = JSON.parse(rawArguments);
    console.log(
      "[assignmentsDeadlinesAgent] Parsed JSON result:",
      JSON.stringify(result, null, 2)
    );

    let assignments = result.assignments;
    const totalPoints = result.totalPoints || 0;
    const totalPercentage = result.totalPercentage || 0;
    const gradingSystem = result.gradingSystem || "none";

    console.log("[assignmentsDeadlinesAgent] Raw extraction results:", {
      totalPoints,
      totalPercentage,
      gradingSystem,
      assignmentsCount: assignments.length,
      sampleAssignments: assignments.slice(0, 3).map((a) => ({
        name: a.name,
        type: a.type,
        points: a.points,
        percentage: a.percentage,
      })),
    });

    // If no assignments were found but we have text that looks like assignments, try a fallback extraction
    if (assignments.length === 0) {
      console.log(
        "[assignmentsDeadlinesAgent] No assignments found, attempting fallback extraction..."
      );
      const fallbackAssignments = extractFallbackAssignments(cleanedText);
      if (fallbackAssignments.length > 0) {
        console.log(
          "[assignmentsDeadlinesAgent] Fallback extraction found",
          fallbackAssignments.length,
          "assignments"
        );
        assignments = fallbackAssignments;
      }
    }

    // Sort assignments by due date for consistent ordering
    assignments.sort((a, b) => {
      if (!a.dueDate && !b.dueDate) return 0;
      if (!a.dueDate) return 1;
      if (!b.dueDate) return -1;
      return a.dueDate.localeCompare(b.dueDate);
    });

    // Calculate weights in code for accuracy
    if (gradingSystem === "points" && totalPoints > 0) {
      console.log(
        "[assignmentsDeadlinesAgent] Processing points-based grading with total points:",
        totalPoints
      );

      // Points-based grading - use the points as provided by the LLM
      assignments = assignments.map((a) => ({
        ...a,
        weight:
          typeof a.points === "number" && a.points > 0
            ? Number((a.points / totalPoints).toFixed(2))
            : 0,
      }));
    } else if (gradingSystem === "percentage" && totalPercentage > 0) {
      console.log(
        "[assignmentsDeadlinesAgent] Processing percentage-based grading with total percentage:",
        totalPercentage
      );

      // Percentage-based grading - use the percentage as provided by the LLM
      assignments = assignments.map((a) => ({
        ...a,
        weight:
          typeof a.percentage === "number" && a.percentage > 0
            ? Number((a.percentage / 100).toFixed(2))
            : 0,
      }));
    } else {
      console.log(
        "[assignmentsDeadlinesAgent] No valid grading system found. Setting all weights to 0.",
        {
          gradingSystem,
          totalPoints,
          totalPercentage,
        }
      );
      // No valid grading system found, set all weights to 0
      assignments = assignments.map((a) => ({ ...a, weight: 0 }));
    }

    console.log(
      "[assignmentsDeadlinesAgent] Final assignments with weights:",
      assignments.map((a) => ({
        name: a.name,
        type: a.type,
        weight: a.weight,
        weightAsPercentage: a.weight ? `${(a.weight * 100).toFixed(1)}%` : "0%",
      }))
    );

    return assignments;
  } catch (error) {
    const rawOutput =
      response.choices[0]?.message?.function_call?.arguments || null;
    console.error("Failed to parse assignment output:", error);
    if (rawOutput) {
      console.error("Raw LLM output:", rawOutput);
    }
    return [];
  }
}

// Fallback function to extract assignments when LLM fails
function extractFallbackAssignments(text) {
  console.log(
    "[assignmentsDeadlinesAgent] Running fallback extraction on text length:",
    text.length
  );

  const assignments = [];
  const lines = text.split(/\r?\n/);

  // Look for patterns that suggest assignments with due dates
  const assignmentPatterns = [
    // Pattern: Assignment Name - Due Date
    /^([^-]+?)\s*[-–]\s*(\d{1,2}\/\d{1,2}|\d{1,2}-\d{1,2}|\w+\s+\d{1,2})/i,
    // Pattern: Due Date: Assignment Name
    /(\d{1,2}\/\d{1,2}|\d{1,2}-\d{1,2}|\w+\s+\d{1,2})\s*[:]\s*([^-]+)/i,
    // Pattern: Assignment Name (Due: Date)
    /([^(]+?)\s*\([Dd]ue\s*[:]\s*(\d{1,2}\/\d{1,2}|\d{1,2}-\d{1,2}|\w+\s+\d{1,2})\)/i,
  ];

  const assignmentKeywords = [
    "homework",
    "assignment",
    "quiz",
    "exam",
    "test",
    "midterm",
    "final",
    "project",
    "paper",
    "report",
    "lab",
    "discussion",
    "participation",
    "syllabus",
    "setup",
    "survey",
    "introduction",
    "orientation",
    "profile",
    "registration",
    "icebreaker",
    "bio",
    "assessment",
    "contract",
    "platform",
    "connection",
    "canvas",
    "blackboard",
    "brightspace",
    "moodle",
    "task",
    "activity",
    "due",
    "deadline",
    "submit",
    "post",
    "complete",
    "finish",
    "turn in",
    "hand in",
  ];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (line.length < 5) continue;

    // Check if line contains assignment keywords or has a date pattern
    const hasAssignmentKeyword = assignmentKeywords.some((keyword) =>
      line.toLowerCase().includes(keyword)
    );

    // Also check for date patterns that might indicate assignments
    const hasDatePattern =
      /\d{1,2}\/\d{1,2}|\d{1,2}-\d{1,2}|\w+\s+\d{1,2}/.test(line);

    if (hasAssignmentKeyword || hasDatePattern) {
      console.log(
        "[assignmentsDeadlinesAgent] Found potential assignment line:",
        line
      );

      // Try to extract assignment name and due date
      let assignmentName = line;
      let dueDate = "";

      // Try different patterns
      for (const pattern of assignmentPatterns) {
        const match = line.match(pattern);
        if (match) {
          if (match[1] && match[2]) {
            assignmentName = match[1].trim();
            dueDate = match[2].trim();
            break;
          }
        }
      }

      // If no pattern matched, try to extract date from the line
      if (!dueDate) {
        const dateMatch = line.match(
          /(\d{1,2}\/\d{1,2}|\d{1,2}-\d{1,2}|\w+\s+\d{1,2})/
        );
        if (dateMatch) {
          dueDate = dateMatch[1];
        }
      }

      // Normalize the date
      const normalizedDate = dueDate ? normalizeDate(dueDate) : null;

      // Only add assignment if we have a valid name and date
      if (assignmentName && assignmentName.length > 0) {
        assignments.push({
          name: assignmentName,
          dueDate: normalizedDate,
          type: type,
          points: 0,
          percentage: 0,
          confidence: 0.5
        });
      }

      // Determine assignment type
      let type = "Assignment";
      if (line.toLowerCase().includes("quiz")) {
        if (line.toLowerCase().includes("syllabus")) type = "Syllabus Quiz";
        else type = "Quiz";
      } else if (line.toLowerCase().includes("exam")) {
        // Handle individual exam types
        if (
          line.toLowerCase().includes("exam 1") ||
          line.toLowerCase().includes("first exam")
        )
          type = "Exam 1";
        else if (
          line.toLowerCase().includes("exam 2") ||
          line.toLowerCase().includes("second exam")
        )
          type = "Exam 2";
        else if (
          line.toLowerCase().includes("exam 3") ||
          line.toLowerCase().includes("third exam")
        )
          type = "Exam 3";
        else if (line.toLowerCase().includes("midterm")) type = "Midterm Exam";
        else if (line.toLowerCase().includes("final")) type = "Final Exam";
        else type = "Exam";
      } else if (line.toLowerCase().includes("test")) {
        // Handle individual test types
        if (
          line.toLowerCase().includes("test 1") ||
          line.toLowerCase().includes("first test")
        )
          type = "Test 1";
        else if (
          line.toLowerCase().includes("test 2") ||
          line.toLowerCase().includes("second test")
        )
          type = "Test 2";
        else if (
          line.toLowerCase().includes("test 3") ||
          line.toLowerCase().includes("third test")
        )
          type = "Test 3";
        else type = "Test";
      } else if (line.toLowerCase().includes("project")) type = "Project";
      else if (
        line.toLowerCase().includes("paper") ||
        line.toLowerCase().includes("report")
      )
        type = "Paper";
      else if (line.toLowerCase().includes("homework")) type = "Homework";
      else if (line.toLowerCase().includes("lab")) type = "Lab";
      else if (line.toLowerCase().includes("discussion")) type = "Discussion";
      else if (line.toLowerCase().includes("participation"))
        type = "Participation";
      else if (line.toLowerCase().includes("syllabus")) type = "Syllabus Quiz";
      else if (
        line.toLowerCase().includes("setup") ||
        line.toLowerCase().includes("connection")
      )
        type = "Course Setup";
      else if (line.toLowerCase().includes("survey")) type = "Survey";
      else if (
        line.toLowerCase().includes("introduction") ||
        line.toLowerCase().includes("orientation")
      )
        type = "Introduction";
      else if (
        line.toLowerCase().includes("profile") ||
        line.toLowerCase().includes("bio")
      )
        type = "Profile Setup";
      else if (line.toLowerCase().includes("registration"))
        type = "Registration";
      else if (line.toLowerCase().includes("icebreaker")) type = "Icebreaker";
      else if (line.toLowerCase().includes("assessment")) type = "Assessment";
      else if (line.toLowerCase().includes("contract"))
        type = "Learning Contract";

      // assignments.push({
      //   name: assignmentName,
      //   dueDate: dueDate,
      //   type: type,
      //   points: 0,
      //   percentage: 0,
      //   confidence: 0.5, // Lower confidence for fallback extraction
      //   weight: 0,
      // });
    }
  }

  console.log(
    "[assignmentsDeadlinesAgent] Fallback extraction found",
    assignments.length,
    "assignments"
  );
  return assignments;
}

module.exports = {
  assignmentsAndDeadlinesAgent,
};
