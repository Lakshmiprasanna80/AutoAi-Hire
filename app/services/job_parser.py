from typing import Any, Dict

from app.services.gemini_client import GeminiClient


class JobParser:
    def __init__(self, gemini_client: GeminiClient | None = None):
        self.gemini = gemini_client or GeminiClient()

    def parse_job_text(self, raw_text: str) -> Dict[str, Any]:
        prompt = f"""
You are an expert job description parser. Parse the following raw job posting text and return STRICT JSON only.

RULES:
- Return ONLY valid JSON, no markdown fences, no explanation.
- Never invent companies, roles, dates, or skills not present in the text.
- If a field is not found, use null or an empty list.
- Extract experience level as: "Fresher", "0-1 years", "1-3 years", "2-5 years", "5+ years", or null.
- Extract skills as a list of strings.
- If application link is present, extract it exactly.

Raw job text:
\"\"\"{raw_text}\"\"\"

JSON schema:
{{
  "source": "manual",
  "company_name": string or null,
  "job_title": string or null,
  "location": string or null,
  "experience_required": string or null,
  "job_description": string or null,
  "required_skills": [string],
  "application_link": string or null,
  "application_deadline": string or null
}}
"""
        return self.gemini.generate_json(prompt)
