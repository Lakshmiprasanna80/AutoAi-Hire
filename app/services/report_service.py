"""Step 4 + 5: dated folder organization + 7 AM email report (with date/time/data stamps).

Folder layout (exactly as you asked):
  Job_Opportunities/
    YYYY-MM-DD/
      Company_Name/
        Job_Description.txt
        Customized_Resume.pdf
        job_details.json        <- full data: date, time, company, role, match, link
      Daily_Report_YYYY-MM-DD_HHMM.txt
  Daily_Reports/
    YYYY-MM-DD_HH-MM-SS_report.txt   <- every run also archived here with timestamp
"""
import json
import os
import re
import smtplib
from datetime import datetime
from email.message import EmailMessage
from typing import Any, Dict, List

from app.core.config import settings


def _slug(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", str(text or "")).strip()
    return re.sub(r"\s+", "_", text) or "Unknown"


class ReportService:
    def __init__(self, base_dir: str = "Job_Opportunities"):
        self.base_dir = base_dir

    def today_folder(self, now: datetime | None = None) -> str:
        now = now or datetime.now()
        return os.path.join(self.base_dir, now.strftime("%Y-%m-%d"))

    def save_job_folder(
        self,
        job: Any,
        customized_resume_path: str | None,
        tailored_keywords: Dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> Dict[str, Any]:
        """Create dated folder per company and write JD + details JSON (+ resume copy)."""
        import shutil

        now = now or datetime.now()
        company_folder = os.path.join(self.today_folder(now), _slug(job.company_name))
        os.makedirs(company_folder, exist_ok=True)

        jd_path = os.path.join(company_folder, "Job_Description.txt")
        with open(jd_path, "w", encoding="utf-8") as f:
            f.write(f"Company: {job.company_name}\nRole: {job.job_title}\n")
            f.write(f"Location: {job.location or ''}\nExperience: {job.experience_required or ''}\n")
            f.write(f"Skills: {', '.join(job.required_skills or [])}\n")
            f.write(f"Match: {job.match_percentage}%\nApply: {job.application_link or ''}\n")
            f.write(f"Deadline: {job.application_deadline or ''}\n")
            f.write("\n--- Job Description ---\n")
            f.write(job.job_description or "(see telegram_messages.txt / source post)")

        details = {
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "datetime_ist": now.isoformat(timespec="seconds"),
            "job_id": job.id,
            "company_name": job.company_name,
            "job_title": job.job_title,
            "location": job.location,
            "experience_required": job.experience_required,
            "required_skills": job.required_skills,
            "match_percentage": job.match_percentage,
            "match_notes": job.resume_match_notes,
            "application_link": job.application_link,
            "application_deadline": job.application_deadline,
            "status": job.status,
            "source": job.source,
            "customized_resume_path": customized_resume_path,
            "ats_keywords": tailored_keywords or {},
        }
        details_path = os.path.join(company_folder, "job_details.json")
        with open(details_path, "w", encoding="utf-8") as f:
            json.dump(details, f, indent=2, ensure_ascii=False)

        resume_copy = None
        if customized_resume_path and os.path.exists(customized_resume_path):
            resume_copy = os.path.join(company_folder, "Customized_Resume.pdf")
            if os.path.abspath(customized_resume_path) != os.path.abspath(resume_copy):
                shutil.copyfile(customized_resume_path, resume_copy)

        return {"folder": company_folder, "jd_path": jd_path, "details_path": details_path, "resume_path": resume_copy}

    def build_daily_report(self, jobs: List[Any], now: datetime | None = None) -> Dict[str, Any]:
        now = now or datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        matched = [j for j in jobs if (j.match_percentage or 0) >= 70]
        matched.sort(key=lambda j: j.match_percentage or 0, reverse=True)

        lines = [
            f"AutoHire AI - Daily Job Opportunities",
            f"Date: {date_str}   Time: {time_str} ({settings.TIMEZONE})",
            f"Jobs discovered (in DB): {len(jobs)}",
            f"Matching jobs (>=70%): {len(matched)}",
            "",
        ]
        for j in matched:
            lines.append(f"- {j.company_name} — {j.job_title} — {j.match_percentage}% match")
            lines.append(f"  Location: {j.location or '-'} | Experience: {j.experience_required or '-'}")
            lines.append(f"  Skills: {', '.join(j.required_skills or []) or '-'}")
            lines.append(f"  Apply: {j.application_link or '-'}")
            lines.append(f"  Resume: {j.customized_resume_path or 'see folder'}")
            lines.append("")

        report_text = "\n".join(lines)

        # Save into today's folder + archive with full datetime stamp
        today_dir = self.today_folder(now)
        os.makedirs(today_dir, exist_ok=True)
        daily_path = os.path.join(today_dir, f"Daily_Report_{date_str}_{now.strftime('%H%M')}.txt")
        with open(daily_path, "w", encoding="utf-8") as f:
            f.write(report_text)

        archive_dir = os.path.join(self.base_dir, "..", "Daily_Reports")
        os.makedirs(archive_dir, exist_ok=True)
        archive_path = os.path.join(archive_dir, f"{date_str}_{now.strftime('%H-%M-%S')}_report.txt")
        with open(archive_path, "w", encoding="utf-8") as f:
            f.write(report_text)

        subject = f"AutoHire AI - Daily Job Opportunities ({date_str})"
        return {
            "subject": subject,
            "body": report_text,
            "jobs": matched,
            "daily_report_path": daily_path,
            "archive_path": archive_path,
            "date": date_str,
            "time": time_str,
        }

    def send_email(self, report: Dict[str, Any], attachments: List[str] | None = None) -> Dict[str, Any]:
        """Send via Gmail SMTP if configured; otherwise save a ready-to-send .eml draft.

        This NEVER silently claims an email was sent. Status tells the truth:
        - sent      : real email delivered via SMTP
        - draft_only: no Gmail config -> .eml file saved in today's folder
        """
        to_addr = settings.REPORT_EMAIL_TO
        gmail_user = settings.GMAIL_ADDRESS
        gmail_pass = settings.GMAIL_APP_PASSWORD

        msg = EmailMessage()
        msg["Subject"] = report["subject"]
        msg["From"] = gmail_user or "autohire-ai@localhost"
        msg["To"] = to_addr or "not-configured@localhost"
        msg.set_content(report["body"])

        for path in attachments or []:
            if path and os.path.exists(path):
                with open(path, "rb") as fh:
                    data = fh.read()
                msg.add_attachment(data, maintype="application", subtype="pdf",
                                   filename=os.path.basename(path))

        if to_addr and gmail_user and gmail_pass:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                smtp.login(gmail_user, gmail_pass)
                smtp.send_message(msg)
            return {"status": "sent", "to": to_addr, "subject": report["subject"]}

        # Draft mode: save .eml next to the daily report so nothing is lost / faked
        today_dir = self.today_folder()
        os.makedirs(today_dir, exist_ok=True)
        eml_path = os.path.join(today_dir, f"Email_Draft_{datetime.now().strftime('%Y-%m-%d_%H%M%S')}.eml")
        with open(eml_path, "wb") as f:
            f.write(msg.as_bytes())
        return {
            "status": "draft_only",
            "reason": "REPORT_EMAIL_TO / GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set in .env",
            "eml_path": eml_path,
            "subject": report["subject"],
        }
