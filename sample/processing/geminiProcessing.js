// functions/geminiProcessing.js
const functions = require('firebase-functions/v2');
const { defineSecret } = require('firebase-functions/params');
const { GoogleGenerativeAI } = require('@google/generative-ai');

// Define secret
const GOOGLE_AI_API_KEY = defineSecret('GOOGLE_AI_API_KEY');

async function initializeGemini() {
  try {
    // Get the secret value instead of process.env
    const apiKey = GOOGLE_AI_API_KEY.value();
    
    // Enhanced logging
    console.log('API Key status:', {
      exists: !!apiKey,
      length: apiKey ? apiKey.length : 0,
      type: typeof apiKey
    });
    
    if (!apiKey) {
      throw new Error('Missing Google AI API key');
    }
    
    const genAI = new GoogleGenerativeAI(apiKey);
    
    // Test initialization
    const model = genAI.getGenerativeModel({ model: "gemini-pro" });
    console.log('Gemini model initialized successfully');
    
    return genAI;
  } catch (error) {
    console.error('Gemini initialization error details:', {
      message: error.message,
      stack: error.stack,
      name: error.name
    });
    throw new Error(`Failed to initialize Gemini: ${error.message}`);
  }
}

function cleanJsonString(str) {
  try {
    const cleaned = str.replace(/```json\n?/g, '').replace(/```\n?/g, '').trim();
    // Verify it's valid JSON
    JSON.parse(cleaned);
    return cleaned;
  } catch (error) {
    console.error('JSON cleaning error:', error);
    throw new Error('Invalid JSON response from Gemini');
  }
}

// Reuse the same helper function for splitting syllabus
function splitSyllabusIntoSections(text) {
  const gradingSection = text.match(
    /(?:grade.*distribution|grading.*breakdown|evaluation|assessment|grading.*criteria|course.*requirements).*?(?=\n\n)/is
  )?.[0] || '';
  
  const scheduleSection = text.match(
    /(?:schedule|calendar|course.*outline|weekly.*schedule|course.*timeline|class.*schedule).*?$/is
  )?.[0] || '';
  
  return {
    grading: gradingSection,
    schedule: scheduleSection,
    remainder: text.replace(gradingSection, '').replace(scheduleSection, '').trim()
  };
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

async function extractAssignmentsFromText(text, courseCode = 'UNKNOWN_COURSE') {
  let genAI;
  try {
    genAI = await initializeGemini();
    if (!genAI) {
      console.error('Failed to initialize Gemini');
      return;
    }
    
    const model = genAI.getGenerativeModel({ model: "gemini-pro" });
    
    if (!courseCode || typeof courseCode !== 'string') {
      courseCode = 'UNKNOWN_COURSE';
    }
    
    courseCode = courseCode.trim().toUpperCase();
    const sections = splitSyllabusIntoSections(text);
    
    try {
      const prompt = `You are an expert syllabus parser extracting course codes and assignment information.

EXTRACTION RULES:

1. Course Code:
- Extract course code (e.g., "MATH122") from any section
- Course codes typically follow pattern: [LETTERS][NUMBERS]
- Prefer codes from headers/title
- If there are more than one course code, use the first one you find

2. Assignment Detection Process:
a) First scan grading section to identify ALL graded work
b) Then scan schedule section for specific due dates
   - Match with graded components
   - Find associated due dates
   - Identify recurring patterns

3. Date Processing:
- Convert all dates to YYYY-MM-DD format
- For recurring assignments, use schedule context
- Skip times of day
- Use final date for date ranges

Return only this JSON structure:
{
  "courseCode": "extracted code or ${courseCode}",
  "assignments": [
    {
      "name": "string",
      "dueDate": "YYYY-MM-DD",
      "course": "courseCode"
    }
  ]
}

GRADING:
${sections.grading}

SCHEDULE:
${sections.schedule}

CONTENT:
${sections.remainder}`;

      const result = await model.generateContent(prompt);
      const response = await result.response;
      const cleanedResponse = cleanJsonString(response.text());
      const data = JSON.parse(cleanedResponse);

      const extractedCourseCode = data.courseCode || courseCode;
      console.log('Extracted course code:', extractedCourseCode);

      const normalizedAssignments = (data.assignments || [])
        .map(assignment => {
          const normalizedDate = assignment.dueDate ? normalizeDate(assignment.dueDate) : null;
          return {
            name: assignment.name?.trim() || 'Untitled Assignment',
            dueDate: normalizedDate,
            course: (assignment.course || extractedCourseCode).trim().toUpperCase()
          };
        })
        .filter(a => a.name && a.name !== 'Untitled Assignment');

      normalizedAssignments.sort((a, b) => {
        if (!a.dueDate && !b.dueDate) return 0;
        if (!a.dueDate) return 1;
        if (!b.dueDate) return -1;
        return new Date(a.dueDate) - new Date(b.dueDate);
      });

      return {
        success: true,
        courseCode: extractedCourseCode,
        assignments: normalizedAssignments,
        metadata: {
          totalCount: normalizedAssignments.length,
          timestamp: new Date().toISOString(),
          sectionsProcessed: {
            hasGrading: !!sections.grading,
            hasSchedule: !!sections.schedule
          }
        }
      };
    } catch (error) { 
      return {
        success: false,
        error: error.message,
        details: error.response?.data || {},
        courseCode: courseCode
      };
    }
  } catch (error) {
    console.error('Extraction error:', error);
    return {
      success: false,
      error: error.message,
      details: error.response?.data || {},
      courseCode
    };
  }
}

module.exports = { extractAssignmentsFromText, initializeGemini };