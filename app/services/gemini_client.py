import json
import re
import time
from typing import Any, Dict

import google.generativeai as genai

from app.core.config import settings


genai.configure(api_key=settings.GEMINI_API_KEY)


def clean_json_text(text: str) -> str:
    """Strip fences and repair common Gemini JSON issues (control chars)."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 1)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0]
    # Remove raw control characters inside strings that break strict parsing
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    return text.strip()


def loads_lenient(text: str):
    cleaned = clean_json_text(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return json.loads(cleaned, strict=False)


class GeminiClient:
    def __init__(self, model_name: str | None = None):
        self.model = genai.GenerativeModel(model_name or settings.GEMINI_MODEL)

    def generate_json(self, prompt: str, retries: int = 3) -> Dict[str, Any]:
        """Call Gemini with retry/backoff for free-tier rate limits (429/504)."""
        last_exc = None
        for attempt in range(retries):
            try:
                response = self.model.generate_content(prompt)
                return loads_lenient(response.text)
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                msg = str(exc)
                if attempt < retries - 1 and any(s in msg for s in ("429", "504", "Deadline", "quota")):
                    wait = 20 * (attempt + 1)
                    print(f"[Gemini] rate/timeout, retrying in {wait}s (attempt {attempt+1})...")
                    time.sleep(wait)
                    continue
                raise
        raise last_exc  # type: ignore[misc]

    def generate_text(self, prompt: str, retries: int = 2) -> str:
        last_exc = None
        for attempt in range(retries + 1):
            try:
                response = self.model.generate_content(prompt)
                return (response.text or "").strip()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt < retries:
                    time.sleep(15 * (attempt + 1))
                    continue
                raise
        raise last_exc  # type: ignore[misc]

    def extract_profile(self, resume_text: str) -> Dict[str, Any]:
        prompt = f"""
You are an expert resume parser. Parse the following resume text and return STRICT JSON only.

RULES:
- Return ONLY valid JSON, no markdown fences, no explanation.
- Never invent skills, companies, or dates that are not in the text.
- If a field is not found, use null or an empty list/string.
- Extract exact skills listed under each category.
- Extract all projects, experience, education, certifications.

Resume text:
\"\"\"{resume_text}\"\"\"

JSON schema:
{{
  "name": string or null,
  "headline": string or null,
  "email": string or null,
  "phone": string or null,
  "location": string or null,
  "summary": string or null,
  "experience_years": number or null,
  "experience_level": "Fresher" | "Mid" | "Senior" | null,
  "skills": {{
    "languages": [string],
    "frameworks": [string],
    "databases": [string],
    "tools": [string],
    "concepts": [string]
  }},
  "experience": [{{
    "title": string,
    "company": string,
    "start_date": string or null,
    "end_date": string or null,
    "technologies": [string],
    "description": [string]
  }}],
  "projects": [{{
    "name": string,
    "technologies": [string],
    "year": string or null,
    "description": [string]
  }}],
  "education": [{{
    "degree": string,
    "institution": string,
    "graduated": string or null,
    "cgpa": string or null
  }}],
  "certifications": [{{
    "name": string,
    "issuer": string,
    "year": string or null
  }}],
  "links": [{{
    "label": string,
    "url": string
  }}]
}}
"""
        return self.generate_json(prompt)
