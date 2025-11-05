const courseCodeSchema = {
  name: "extractCourseCode",
  description: "Extract course code and section from syllabus text",
  parameters: {
    type: "object",
    properties: {
      courseCode: {
        type: "string",
        description: "Course code (e.g., MATH101)",
      },
      section: {
        type: "string",
        description: "Section code (e.g., 001, 002, A, B, M15, etc.)",
      },
      confidence: {
        type: "number",
        minimum: 0,
        maximum: 1,
        description:
          "Confidence score in the accuracy of the extracted course code and section",
      },
    },
    required: ["courseCode", "section", "confidence"],
  },
};

const courseCodeExtractionPrompt = `
  EXTRACTION RULES:

  1. Course Code:
  - Extract the course code (e.g., "MATH122") from any section of the syllabus text or from the file name if present.
  - Course codes typically follow the pattern: [LETTERS][NUMBERS] (e.g., MATH101, ENGL202, CSCE204).
  - Prefer codes from headers, title, course information sections, or the file name.
  - If there are more than one course code, use the first one you find.
  - If you are not confident, return an empty string and set confidence to 0.
  - Only return the code itself, not the course name or section.
  - Return ONLY the course code string, with NO extra text, numbers, symbols, or explanation.
  - Do NOT include any timestamps, section numbers, or additional context.
  - Examples:
    - Good: "MATH101"
    - Good: "CSCE204"
    - Bad: "MATH101 - 1712345678"
    - Bad: "Course code: MATH101"
    - Bad: "MATH101 Section 001"
    - Bad: "MATH101, Spring 2024"

  2. Section Code:
  - Extract the section code that distinguishes this specific class section from others.
  - Section codes typically follow patterns like: "001", "002", "003", "A", "B", "C", "01", "02", etc.
  - Look for section codes near the course code, often separated by spaces, dashes, or in parentheses.
  - Section codes may also appear in headers, course information tables, class schedules, in parentheses after the course code, or in the file name.
  - If the section code is in a table, header, parentheses, or file name, extract it.
  - If no section code is found, return an empty string.
  - Do NOT include the word "Section" or any extra text, just the code itself.
  - Examples:
    - Good: "001" (from "MATH101 001", "MATH101-001", "MATH101 (001)", a table row labeled "Section: 001", or a file named "MATH101-001.pdf")
    - Good: "A" (from "MATH101 A", "MATH101 Section A", "MATH101 (A)", or a file named "MATH101_A_Syllabus.pdf")
    - Good: "02" (from "MATH101 02")
    - Bad: "Section 001" (include only the code)
    - Bad: "MATH101-001" (separate course and section)
    - Bad: "001 - Spring 2024" (just "001")
    - Good: "M15" (from "CSCE204-M15" or "CSCE204 (M15)", or a file named "CSCE204-M15.pdf")
    - Good: "B" (from a table cell labeled "Section: B" or a file named "Course_B.pdf")
`;

// Accept fileName as an optional second argument
async function courseCodeAgent(syllabusText, openai, fileName = "") {
  console.log(
    "[courseCodeAgent] Input syllabus text length:",
    syllabusText.length
  );
  if (fileName) {
    console.log("[courseCodeAgent] File name provided:", fileName);
  }
  const userPrompt = fileName
    ? `Extract the course code and section from this syllabus text and file name.\n\nSYLLABUS TEXT:\n${syllabusText}\n\nFILE NAME:\n${fileName}`
    : `Extract the course code and section from this syllabus text:\n\n${syllabusText}`;
  const response = await openai.chat.completions.create({
    model: "gpt-4.1-nano",
    messages: [
      {
        role: "system",
        content: courseCodeExtractionPrompt,
      },
      {
        role: "user",
        content: userPrompt,
      },
    ],
    functions: [courseCodeSchema],
    function_call: { name: "extractCourseCode" },
    temperature: 0,
    max_tokens: 100,
  });

  try {
    const rawArguments = response.choices[0].message.function_call.arguments;
    console.log(
      "[courseCodeAgent] Raw model function_call.arguments:",
      rawArguments
    );
    const result = JSON.parse(rawArguments);
    const trimmedCode = result.courseCode.trim();
    const trimmedSection = result.section.trim();
    console.log(
      "[courseCodeAgent] Final extracted course code:",
      trimmedCode,
      "| Section:",
      trimmedSection,
      "| Confidence:",
      result.confidence
    );
    return {
      courseCode: trimmedCode,
      section: trimmedSection,
      confidence: result.confidence,
    };
  } catch (error) {
    console.error(
      "[courseCodeAgent] Failed to parse course code output:",
      error
    );
    return { courseCode: "", section: "", confidence: 0 };
  }
}

module.exports = {
  courseCodeAgent,
};
