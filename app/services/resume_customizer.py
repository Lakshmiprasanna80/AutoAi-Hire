"""Step 3: ATS resume optimization — tailor resume to one job WITHOUT inventing skills."""
import os
from typing import Any, Dict, List

from app.services.gemini_client import GeminiClient


class ResumeCustomizer:
    def __init__(self, gemini_client: GeminiClient | None = None):
        self.gemini = gemini_client or GeminiClient()

    def build_tailored_profile(
        self, resume_profile: Dict[str, Any], job_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        prompt = f"""
You are an expert ATS resume optimizer. Tailor this candidate's resume to ONE job description.

CRITICAL RULES:
- NEVER invent skills, tools, companies, dates, or experience the candidate does not have.
- You may only re-order, re-phrase, and emphasize EXISTING skills/projects/experience from the profile.
- If the job needs a skill the candidate lacks, do NOT add it. List it in missing_skills.
- Extract ATS keywords from the job and mark which ones the candidate genuinely matches.
- Rewrite the summary to target this job using only true qualifications.
- Re-order experience/project bullet points to put the most relevant ones first. Do not change facts/numbers.

CANDIDATE PROFILE:
{resume_profile}

JOB:
{job_details}

Return STRICT JSON only (no fences):
{{
  "target_headline": string,
  "target_summary": string,
  "ats_keywords_matched": [string],
  "ats_keywords_missing": [string],
  "emphasized_skills": [string],
  "experience": [{{"title": string, "company": string, "start_date": string, "end_date": string, "technologies": [string], "description": [string]}}],
  "projects": [{{"name": string, "technologies": [string], "year": string, "description": [string]}}]
}}
"""
        return self.gemini.generate_json(prompt)

    @staticmethod
    def _safe(value) -> str:
        return str(value or "").encode("ascii", "replace").decode("ascii")

    def render_pdf(
        self,
        resume_profile: Dict[str, Any],
        tailored: Dict[str, Any],
        job_details: Dict[str, Any],
        output_path: str,
    ) -> str:
        """Render a clean ATS-friendly one/two-page PDF with reportlab."""
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, HRFlowable, ListFlowable, ListItem

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        doc = SimpleDocTemplate(
            output_path, pagesize=A4,
            leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
            title=f"Resume - {job_details.get('company_name','')} - {job_details.get('job_title','')}",
            author=str(resume_profile.get("name") or ""),
        )
        styles = getSampleStyleSheet()
        name_style = ParagraphStyle("Name", parent=styles["Title"], fontSize=20, spaceAfter=2)
        sub_style = ParagraphStyle("Sub", parent=styles["Normal"], alignment=1, fontSize=11, textColor="#333333", spaceAfter=2)
        h_style = ParagraphStyle("H", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4, borderPadding=(0, 0, 2, 0))
        body = styles["Normal"]
        body.fontSize = 10
        body.leading = 14

        def bullets(items: List[str]):
            if not items:
                return []
            lis = [ListItem(Paragraph(self._safe(x), body)) for x in items]
            return [ListFlowable(lis, bulletType="bullet", leftIndent=14)]

        story = []
        story.append(Paragraph(self._safe(resume_profile.get("name")), name_style))
        headline = tailored.get("target_headline") or resume_profile.get("headline") or ""
        story.append(Paragraph(self._safe(headline), sub_style))

        contact_bits = [resume_profile.get("email"), resume_profile.get("phone"), resume_profile.get("location")]
        links = resume_profile.get("links") or []
        for lnk in links:
            if isinstance(lnk, dict) and lnk.get("url"):
                contact_bits.append(lnk["url"])
        contact_bits = [self._safe(b) for b in contact_bits if b]
        if contact_bits:
            story.append(Paragraph(" | ".join(contact_bits), sub_style))
        story.append(HRFlowable(width="100%", thickness=1))
        story.append(Spacer(1, 6))

        story.append(Paragraph("Summary", h_style))
        summary = tailored.get("target_summary") or resume_profile.get("summary") or ""
        story.append(Paragraph(self._safe(summary), body))

        skills: Dict[str, Any] = resume_profile.get("skills") or {}
        emphasized: List[str] = tailored.get("emphasized_skills") or []
        all_skills: List[str] = []
        for cat in ("languages", "frameworks", "databases", "tools", "concepts"):
            vals = skills.get(cat) or []
            label = cat.capitalize()
            if vals:
                story.append(Paragraph(f"{label}", h_style))
                story.append(Paragraph(self._safe(", ".join(str(v) for v in vals)), body))
                all_skills.extend(str(v) for v in vals)
        if emphasized:
            story.append(Paragraph("Key Skills for this Role", h_style))
            story.append(Paragraph(self._safe(", ".join(str(v) for v in emphasized)), body))

        story.append(Paragraph("Experience", h_style))
        for exp in (tailored.get("experience") or resume_profile.get("experience") or []):
            if not isinstance(exp, dict):
                continue
            title = self._safe(exp.get("title"))
            company = self._safe(exp.get("company"))
            dates = " - ".join([self._safe(exp.get("start_date")), self._safe(exp.get("end_date"))]).strip(" -")
            story.append(Paragraph(f"<b>{title}</b> — {company} ({dates})", body))
            techs = exp.get("technologies") or []
            if techs:
                story.append(Paragraph(self._safe(", ".join(str(t) for t in techs)), body))
            story.extend(bullets([str(d) for d in (exp.get("description") or [])]))

        story.append(Paragraph("Projects", h_style))
        for proj in (tailored.get("projects") or resume_profile.get("projects") or []):
            if not isinstance(proj, dict):
                continue
            story.append(Paragraph(f"<b>{self._safe(proj.get('name'))}</b> ({self._safe(proj.get('year'))})", body))
            techs = proj.get("technologies") or []
            if techs:
                story.append(Paragraph(self._safe(", ".join(str(t) for t in techs)), body))
            story.extend(bullets([str(d) for d in (proj.get("description") or [])]))

        certs = resume_profile.get("certifications") or []
        if certs:
            story.append(Paragraph("Certifications", h_style))
            items = []
            for c in certs:
                if isinstance(c, dict):
                    items.append(f"{c.get('name','')} — {c.get('issuer','')} ({c.get('year','')})")
                else:
                    items.append(str(c))
            story.extend(bullets(items))

        edu = resume_profile.get("education") or []
        if edu:
            story.append(Paragraph("Education", h_style))
            for e in edu:
                if isinstance(e, dict):
                    story.append(Paragraph(
                        self._safe(f"{e.get('degree','')} — {e.get('institution','')} (Graduated: {e.get('graduated') or ''}, CGPA: {e.get('cgpa') or ''})"), body))
                else:
                    story.append(Paragraph(self._safe(e), body))

        doc.build(story)
        return output_path
