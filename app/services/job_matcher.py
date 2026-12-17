from typing import Any, Dict

from app.services.gemini_client import GeminiClient


class JobMatcher:
    def __init__(self, gemini_client: GeminiClient | None = None):
        self.gemini = gemini_client or GeminiClient()

    def match_resume_to_job(
        self, resume_profile: Dict[str, Any], job_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        prompt = f"""
You are an expert hiring matcher. Compare the candidate's profile with the job description and return STRICT JSON only.

RULES:
- Return ONLY valid JSON, no markdown fences, no explanation.
- Be honest and fair. Do not inflate match scores.
- Match percentage should be 0-100 based on how well candidate's skills/experience align with job requirements.
- Never invent skills or experience.
- Provide specific notes explaining why the match is high or low.
- If candidate lacks required skills for the job, lower the score accordingly.
- For fresher roles, entry-level experience is acceptable.

CANDIDATE PROFILE:
{resume_profile}

JOB DETAILS:
{job_details}

JSON schema:
{{
  "match_percentage": integer,
  "match_level": "Excellent" | "Good" | "Fair" | "Poor",
  "matching_skills": [string],
  "missing_skills": [string],
  "match_notes": string,
  "is_eligible": boolean
}}
"""
        return self.gemini.generate_json(prompt)
