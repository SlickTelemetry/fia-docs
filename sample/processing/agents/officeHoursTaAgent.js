const officeHoursSchema = {
  name: "extractOfficeHoursAndExtraCredit",
  description:
    "Extract instructor/TA info, minimal office hours, and extra credit policy from syllabus text",
  parameters: {
    type: "object",
    properties: {
      instructorName: {
        type: "string",
        description: "Name of the main instructor",
      },
      instructorEmail: {
        type: "string",
        description:
          "Email of the main instructor, or empty string if not found",
      },
      taName: {
        type: "string",
        description: "Name of the TA, or empty string if not found",
      },
      taEmail: {
        type: "string",
        description: "Email of the TA, or empty string if not found",
      },
      officeHours: {
        type: "array",
        items: {
          type: "object",
          properties: {
            time: {
              type: "string",
              description: "Time of the office hours (e.g., 'Mondays 2-4 PM')",
            },
            place: {
              type: "string",
              description:
                "Place/location of the office hours (e.g., 'Room 101', 'Zoom')",
            },
          },
          required: ["time", "place"],
        },
      },
      extraCreditPolicy: {
        type: "object",
        properties: {
          policy: {
            type: "string",
            description:
              "Extra credit policy or empty string if not mentioned.",
          },
          confidence: {
            type: "number",
            minimum: 0,
            maximum: 1,
            description:
              "Confidence score in the accuracy of the extra credit policy information.",
          },
        },
        required: ["policy", "confidence"],
      },
    },
    required: [
      "instructorName",
      "instructorEmail",
      "taName",
      "taEmail",
      "officeHours",
      "extraCreditPolicy",
    ],
  },
};

const officeHoursExtractionPrompt = `
  EXTRACT ONLY THE FOLLOWING FIELDS IN MINIMAL FORM:
  - instructorName: Name of the main instructor (professor). If not found, return empty string.
  - instructorEmail: Email of the main instructor. If not found, return empty string.
  - taName: Name of the TA (Teaching Assistant, Graduate Assistant, or similar). Look for sections or tables labeled 'TA', 'Teaching Assistant', 'Graduate Assistant', 'Lab Assistant', or similar. If not found, return empty string.
  - taEmail: Email of the TA (Teaching Assistant, Graduate Assistant, or similar). Look for sections or tables labeled 'TA', 'Teaching Assistant', 'Graduate Assistant', 'Lab Assistant', or similar. If not found, return empty string.
  - officeHours: Array of objects, each with:
      - time: The time of the office hours (e.g., 'Mondays 2-4 PM', 'By appointment').
      - place: The place/location of the office hours (e.g., 'Room 101', 'Zoom').
    Only include time and place. Do not include instructor, policy, or other fields.
  - extraCreditPolicy: Object with:
      - policy: The extra credit policy as a string, or empty string if not mentioned.
      - confidence: Confidence score (0-1).

  Notes:
  - 'TA' means 'Teaching Assistant' and may also be called 'Graduate Assistant', 'Lab Assistant', or similar.
  - TA information may be in a separate section, table, or list from the instructor.
  - If multiple TAs are listed, return the first one found.
  - Do not include any other fields. Do not add explanations or context. Return empty strings or arrays if not found.
`;

async function officeHoursTaAgent(syllabusText, openai) {
  console.log(
    "[officeHoursTaAgent] Input syllabus text length:",
    syllabusText.length
  );

  const response = await openai.chat.completions.create({
    model: "gpt-4.1-nano",
    messages: [
      {
        role: "system",
        content: officeHoursExtractionPrompt,
      },
      {
        role: "user",
        content: `Extract instructor/TA info, minimal office hours, and extra credit policy from this syllabus:\n\n${syllabusText}`,
      },
    ],
    functions: [officeHoursSchema],
    function_call: { name: "extractOfficeHoursAndExtraCredit" },
    temperature: 0,
    max_tokens: 900,
  });

  try {
    const result = JSON.parse(
      response.choices[0].message.function_call.arguments
    );
    console.log("[officeHoursTaAgent] Extracted result:", result);
    return result;
  } catch (error) {
    console.error("[officeHoursTaAgent] Failed to parse output:", error);
    return {
      instructorName: "",
      instructorEmail: "",
      taName: "",
      taEmail: "",
      officeHours: [],
      extraCreditPolicy: { policy: "", confidence: 0 },
    };
  }
}

module.exports = {
  officeHoursTaAgent,
};
