"""Daily pipeline (Steps 1-5): Telegram -> parse -> match -> tailored resume -> folder -> email.

This is the function the 7 AM trigger calls — locally via APScheduler, or in the
cloud via an external cron (cron-job.org / Railway cron) hitting POST /api/v1/daily/run.
Because the trigger + app live in the cloud, it runs even when your PC is OFF.
"""
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.job import Job
from app.models.profile import UserProfile
from app.services.gemini_client import GeminiClient
from app.services.job_matcher import JobMatcher
from app.services.job_parser import JobParser
from app.services.report_service import ReportService, _slug
from app.services.resume_customizer import ResumeCustomizer


def now_ist() -> datetime:
    try:
        return datetime.now(ZoneInfo(settings.TIMEZONE))
    except Exception:
        return datetime.now()


def profile_to_dict(profile: UserProfile) -> dict:
    return {
        "name": profile.name,
        "headline": profile.headline,
        "email": profile.email,
        "phone": profile.phone,
        "location": profile.location,
        "summary": profile.summary,
        "experience_years": profile.experience_years,
        "experience_level": profile.experience_level,
        "skills": profile.skills,
        "experience": profile.experience,
        "projects": profile.projects,
        "education": profile.education,
        "certifications": profile.certifications,
        "links": profile.links,
    }


def job_to_dict(job: Job) -> dict:
    return {
        "company_name": job.company_name,
        "job_title": job.job_title,
        "location": job.location,
        "experience_required": job.experience_required,
        "job_description": job.job_description,
        "required_skills": job.required_skills,
    }


class DailyRunner:
    def __init__(self):
        self.parser = JobParser()
        self.matcher = JobMatcher()
        self.customizer = ResumeCustomizer()
        self.reports = ReportService()

    # ---------- Step 2 cleanup: retry jobs whose match failed earlier ----------
    def retry_unmatched(self, db, profile_dict) -> int:
        fixed = 0
        for job in db.query(Job).filter(Job.match_percentage.is_(None)).all():
            try:
                match = self.matcher.match_resume_to_job(profile_dict, job_to_dict(job))
                job.match_percentage = match.get("match_percentage")
                job.resume_match_notes = match.get("match_notes")
                db.commit()
                fixed += 1
                print(f"[match-retry] #{job.id} {job.match_percentage}% {job.company_name} - {job.job_title}")
                time.sleep(4)  # stay under free-tier 15 req/min
            except Exception as exc:  # noqa: BLE001
                print(f"[match-retry] #{job.id} failed: {exc}")
        return fixed

    # ---------- Step 1: fetch Telegram and parse new jobs ----------
    def fetch_and_parse_telegram(self, db, limit_per_channel=5, max_parse=10) -> int:
        import asyncio

        from app.services.telegram_client import TelegramJobCollector, get_channels_from_env

        collector = TelegramJobCollector()
        if not collector.is_configured():
            print("[telegram] API_ID/API_HASH missing, skipping fetch")
            return 0

        channels = get_channels_from_env()
        messages = asyncio.run(
            collector.fetch_recent_messages(channels=channels, limit_per_channel=limit_per_channel)
        )
        print(f"[telegram] fetched {len(messages)} raw messages")

        KEYWORDS = ["hiring", "apply", "job", "opening", "off campus", "off-campus",
                    "drive", "fresher", "developer", "engineer", "vacancy", "walk-in",
                    "backend", "java", "software", "analyst", "internship"]

        seen = {((j.company_name or "").strip().lower(), (j.job_title or "").strip().lower())
                for j in db.query(Job).all()}
        saved = 0
        examined = 0
        for item in messages:
            body = (item.get("message") or "").strip()
            if len(body) < 80 or not any(k in body.lower() for k in KEYWORDS):
                continue
            if examined >= max_parse:
                break
            examined += 1
            try:
                parsed = self.parser.parse_job_text(body[:4000])
            except Exception as exc:  # noqa: BLE001
                print(f"[telegram-parse] failed @{item.get('channel')}: {exc}")
                time.sleep(4)
                continue
            company = (parsed.get("company_name") or "").strip()
            title = (parsed.get("job_title") or "").strip()
            if company.lower() in ("", "unknown", "null") or title.lower() in ("", "unknown", "null"):
                continue
            key = (company.lower(), title.lower())
            if key in seen:
                continue
            seen.add(key)
            parsed["company_name"], parsed["job_title"] = company, title
            parsed["source"] = "telegram"
            parsed.setdefault("job_description", body[:4000])
            job = Job(**parsed)
            db.add(job)
            db.commit()
            db.refresh(job)
            saved += 1
            print(f"[telegram] saved #{job.id}: {company} - {title}")
            time.sleep(4)
        return saved

    def match_new_jobs(self, db, profile_dict) -> int:
        matched = 0
        for job in db.query(Job).filter(Job.match_percentage.is_(None)).all():
            try:
                match = self.matcher.match_resume_to_job(profile_dict, job_to_dict(job))
                job.match_percentage = match.get("match_percentage")
                job.resume_match_notes = match.get("match_notes")
                db.commit()
                matched += 1
                print(f"[match] #{job.id} {job.match_percentage}% {job.company_name} - {job.job_title}")
                time.sleep(4)
            except Exception as exc:  # noqa: BLE001
                print(f"[match] #{job.id} failed: {exc}")
        return matched

    # ---------- Step 3 + 5: tailored resume into dated company folder ----------
    def customize_and_file_jobs(self, db, profile_dict, now, min_match=None) -> list:
        min_match = settings.MIN_MATCH_FOR_RESUME if min_match is None else min_match
        jobs = (db.query(Job).filter(Job.match_percentage >= min_match)
                .order_by(Job.match_percentage.desc()).all())
        filed = []
        for job in jobs:
            company_folder = os.path.join(self.reports.today_folder(now), _slug(job.company_name))
            resume_path = os.path.join(company_folder, "Customized_Resume.pdf")
            tailored = {}
            if not os.path.exists(resume_path):
                try:
                    tailored = self.customizer.build_tailored_profile(profile_dict, job_to_dict(job))
                    self.customizer.render_pdf(profile_dict, tailored, job_to_dict(job), resume_path)
                    print(f"[resume] tailored PDF -> {resume_path}")
                    time.sleep(4)
                except Exception as exc:  # noqa: BLE001
                    print(f"[resume] #{job.id} customization failed: {exc}")
                    tailored = {}
            if os.path.exists(resume_path):
                job.customized_resume_path = resume_path
                job.status = "matched"
                db.commit()
            info = self.reports.save_job_folder(job, resume_path if os.path.exists(resume_path) else None,
                                                tailored_keywords=tailored, now=now)
            filed.append({"job_id": job.id, "company": job.company_name, "title": job.job_title,
                          "match": job.match_percentage, **info})
            print(f"[folder] #{job.id} filed -> {info['folder']}")
        return filed

    # ---------- Full daily run ----------
    def run(self, fetch_telegram=False, limit_per_channel=5, max_parse=10, send_email=True) -> dict:
        now = now_ist()
        started = now.isoformat(timespec="seconds")
        print(f"=== AutoHire daily run started {started} ({settings.TIMEZONE}) ===")
        db = SessionLocal()
        try:
            profile = db.query(UserProfile).filter(UserProfile.is_active == True).first()  # noqa: E712
            if not profile:
                return {"status": "error", "detail": "No active resume profile. Upload resume first.",
                        "started_at": started}

            summary = {"started_at": started, "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S")}

            summary["unmatched_retried"] = self.retry_unmatched(db, profile_to_dict(profile))

            if fetch_telegram:
                try:
                    summary["telegram_new_saved"] = self.fetch_and_parse_telegram(
                        db, limit_per_channel=limit_per_channel, max_parse=max_parse)
                except Exception as exc:  # noqa: BLE001 - one source failing must not block the email
                    print(f"[telegram] fetch failed, continuing without it: {exc}")
                    summary["telegram_new_saved"] = 0
                    summary["telegram_error"] = str(exc)
                try:
                    from app.services.email_alerts import collect_from_email
                    summary["alert_emails_new_saved"] = collect_from_email(db)
                except Exception as exc:  # noqa: BLE001
                    print(f"[alerts] failed, continuing without it: {exc}")
                    summary["alert_emails_new_saved"] = 0
                    summary["alert_emails_error"] = str(exc)
                summary["new_matched"] = self.match_new_jobs(db, profile_to_dict(profile))
            else:
                summary["telegram_new_saved"] = 0
                summary["new_matched"] = 0

            filed = self.customize_and_file_jobs(db, profile_to_dict(profile), now)
            summary["filed_jobs"] = filed

            all_jobs = db.query(Job).all()
            report = self.reports.build_daily_report(all_jobs, now=now)
            summary["daily_report_path"] = report["daily_report_path"]
            summary["archive_path"] = report["archive_path"]
            summary["matching_jobs"] = len(report["jobs"])

            if send_email:
                attachments = [f["resume_path"] for f in filed if f.get("resume_path")]
                summary["email"] = self.reports.send_email(report, attachments=attachments)
            else:
                summary["email"] = {"status": "skipped"}

            summary["status"] = "completed"
            summary["finished_at"] = now_ist().isoformat(timespec="seconds")
            print(f"=== Daily run completed: {summary['matching_jobs']} matching jobs ===")
            return summary
        finally:
            db.close()
