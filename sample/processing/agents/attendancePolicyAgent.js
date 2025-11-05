const attendancePolicySchema = {
  name: "extractAttendanceAndLatePolicyMinimal",
  description:
    "Extract only the minimal, direct attendance, submission, and meeting info for the course page.",
  parameters: {
    type: "object",
    properties: {
      attendancePolicy: {
        type: "string",
        description:
          "The core attendance rule only (e.g., is attendance required, how many absences allowed). Short, direct answer.",
      },
      submissionPolicy: {
        type: "string",
        description:
          "A single, clear, human-readable summary of the submission policy, e.g., 'All assignments due by 11:59 PM with a 24-hour grace period with no late assignments allowed.'",
      },
      classMeetingInfo: {
        type: "object",
        properties: {
          locations: {
            type: "string",
            description:
              "All class meeting locations, packed into a single string.",
          },
          meetingTimes: {
            type: "string",
            description:
              "All class meeting times, packed into a single string.",
          },
        },
        required: ["locations", "meetingTimes"],
      },
    },
    required: ["attendancePolicy", "submissionPolicy", "classMeetingInfo"],
  },
};

const minimalExtractionPrompt = `
  You are an expert at extracting only the most essential course policy information for a student dashboard. Return ONLY the following fields, with no extra context or explanation:

  1. attendancePolicy: Only the core attendance rule (e.g., is attendance required, how many absences allowed). Short, direct answer. Example: "Attendance is required. Max 3 unexcused absences."

  2. submissionPolicy: A single, clear, human-readable summary of the submission policy, e.g., "All assignments due by 11:59 PM with a 24-hour grace period with no late assignments allowed." If not found, return an empty string.

  3. classMeetingInfo: An object with:
    - locations: All class meeting locations, packed into a single string (e.g., "Room 101, Science Building; Zoom").
    - meetingTimes: All class meeting times, packed into a single string (e.g., "Tuesdays 9-10:15 AM; Thursdays 2-3 PM").
    Example: { locations: "Room 101, Science Building; Zoom", meetingTimes: "Tuesdays 9-10:15 AM; Thursdays 2-3 PM" }

  Return a valid JSON object with ONLY these fields. Do not include any other information, explanation, or context. If a field is not found, return an empty string for that field.
`;

async function attendancePolicyAgent(syllabusText, openai) {
  const response = await openai.chat.completions.create({
    model: "gpt-4.1-nano",
    messages: [
      {
        role: "system",
        content: minimalExtractionPrompt,
      },
      {
        role: "user",
        content: `Extract the minimal attendance, submission, and meeting info from this syllabus text:\n\n${syllabusText}`,
      },
    ],
    functions: [attendancePolicySchema],
    function_call: { name: "extractAttendanceAndLatePolicyMinimal" },
    temperature: 0.2,
    max_tokens: 512,
  });

  try {
    const rawArguments = response.choices[0].message.function_call.arguments;
    const result = JSON.parse(rawArguments);
    console.log("[attendancePolicyAgent] Result:", result);
    return result;
  } catch (error) {
    console.error(
      "[attendancePolicyAgent] Failed to parse minimal extraction output:",
      error
    );
    // Fallback: Return empty minimal structure
    return {
      attendancePolicy: "",
      submissionPolicy: "",
      classMeetingInfo: { locations: "", meetingTimes: "" },
    };
  }
}

module.exports = {
  attendancePolicyAgent,
};
