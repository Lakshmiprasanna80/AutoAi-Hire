"""Collect jobs from Naukri / Internshala / LinkedIn job-alert emails in your Gmail inbox.

You create job alerts on each site (they email you matches). This reads those emails over IMAP with the
same Gmail app password used for sending, so no site password is ever needed and nothing is scraped.
Gmail needs IMAP enabled (Settings > Forwarding and POP/IMAP).
"""
import email
import imaplib
import re
import time
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from email.message import Message
from html.parser import HTMLParser
from typing import Dict, List

from app.core.config import settings
from app.models.job import Job
from app.services.gemini_client import GeminiClient

MAX_EMAILS = 15
MAX_TEXT = 12000


class _HTMLText(HTMLParser):
    """HTML to text that keeps link targets, so apply links survive."""

    def __init__(self):
        super().__init__()
        self.parts: List[str] = []
        self._href: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
        elif tag in ("br", "p", "div", "tr", "li"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == "a" and self._href and self._href.startswith("http"):
            self.parts.append(f" [{self._href}] ")
            self._href = None

    def handle_data(self, data):
        if data.strip():
            self.parts.append(data.strip() + " ")


def message_to_text(msg: Message) -> str:
    plain, html = "", ""
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if not payload:
            continue
        text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        if ctype == "text/plain":
            plain += text
        else:
            html += text
    if html:
        parser = _HTMLText()
        parser.feed(html)
        text = "".join(parser.parts)
    else:
        text = plain
    return re.sub(r"\n\s*\n+", "\n", text).strip()[:MAX_TEXT]


def sender_sites() -> List[str]:
    return [s.strip().lower() for s in settings.JOB_ALERT_SENDERS.split(",") if s.strip()]


def fetch_alert_emails(days: int = 2) -> List[Dict[str, str]]:
    since = (datetime.utcnow() - timedelta(days=days)).strftime("%d-%b-%Y")
    out: List[Dict[str, str]] = []
    imap = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        imap.login(settings.GMAIL_ADDRESS, settings.GMAIL_APP_PASSWORD)
        imap.select("INBOX", readonly=True)
        for site in sender_sites():
            _, data = imap.search(None, f'(SINCE {since} FROM "{site}")')
            for num in reversed(data[0].split()):
                if len(out) >= MAX_EMAILS:
                    return out
                _, msg_data = imap.fetch(num, "(RFC822)")
                msg = email.message_from_bytes(msg_data[0][1])
                subject = str(make_header(decode_header(msg.get("Subject", ""))))
                body = message_to_text(msg)
                if body:
                    out.append({"site": site, "subject": subject, "body": body})
    finally:
        try:
            imap.logout()
        except Exception:  # noqa: BLE001
            pass
    return out


def extract_jobs(gemini: GeminiClient, site: str, subject: str, body: str) -> List[Dict]:
    prompt = f"""
This is a job-alert email from {site}. List EVERY job it advertises and return STRICT JSON only.

RULES:
- Return ONLY valid JSON, no markdown fences, no explanation.
- Never invent companies, roles, skills or links that are not in the email.
- Links appear in square brackets after their text. Use the link that opens that specific job; else null.
- If a field is not found, use null or an empty list.

Subject: {subject}
Email text:
\"\"\"{body}\"\"\"

JSON schema:
{{"jobs": [{{
  "company_name": string or null,
  "job_title": string or null,
  "location": string or null,
  "experience_required": string or null,
  "job_description": string or null,
  "required_skills": [string],
  "application_link": string or null
}}]}}
"""
    data = gemini.generate_json(prompt)
    jobs = data.get("jobs") if isinstance(data, dict) else data
    return [j for j in (jobs or []) if isinstance(j, dict)]


def collect_from_email(db, fetch=fetch_alert_emails, gemini: GeminiClient | None = None) -> int:
    """Save new jobs found in alert emails. Returns how many were saved."""
    if not (settings.GMAIL_ADDRESS and settings.GMAIL_APP_PASSWORD):
        print("[alerts] Gmail not configured, skipping")
        return 0
    gemini = gemini or GeminiClient()
    seen = {((j.company_name or "").strip().lower(), (j.job_title or "").strip().lower())
            for j in db.query(Job).all()}
    saved = 0
    emails = fetch()
    print(f"[alerts] {len(emails)} alert emails found")
    for item in emails:
        try:
            jobs = extract_jobs(gemini, item["site"], item["subject"], item["body"])
        except Exception as exc:  # noqa: BLE001
            print(f"[alerts] could not read '{item['subject']}': {exc}")
            time.sleep(4)
            continue
        for parsed in jobs:
            company = (parsed.get("company_name") or "").strip()
            title = (parsed.get("job_title") or "").strip()
            if company.lower() in ("", "unknown", "null") or title.lower() in ("", "unknown", "null"):
                continue
            key = (company.lower(), title.lower())
            if key in seen:
                continue
            seen.add(key)
            link = parsed.get("application_link")
            db.add(Job(
                source=f"email:{item['site'].split('.')[0]}",
                company_name=company, job_title=title,
                location=parsed.get("location"),
                experience_required=parsed.get("experience_required"),
                job_description=parsed.get("job_description") or f"{title} at {company}",
                required_skills=parsed.get("required_skills") or [],
                application_link=link if isinstance(link, str) and link.startswith("http") else None,
            ))
            db.commit()
            saved += 1
            print(f"[alerts] saved: {company} - {title}")
        time.sleep(4)  # stay under the Gemini free-tier rate limit
    return saved
