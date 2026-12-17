from typing import Any, Dict

import pymupdf  # PyMuPDF

from app.services.gemini_client import GeminiClient


class ResumeParser:
    def __init__(self, gemini_client: GeminiClient | None = None):
        self.gemini = gemini_client or GeminiClient()

    @staticmethod
    def extract_pdf_text(file_path: str) -> str:
        doc = pymupdf.open(file_path)
        parts = []
        for page in doc:
            parts.append(page.get_text())
        return "\n".join(parts)

    def parse_file(self, file_path: str) -> Dict[str, Any]:
        raw_text = self.extract_pdf_text(file_path)
        return self.parse_text(raw_text)

    def parse_text(self, raw_text: str) -> Dict[str, Any]:
        profile = self.gemini.extract_profile(raw_text)
        profile["raw_text"] = raw_text
        return profile
