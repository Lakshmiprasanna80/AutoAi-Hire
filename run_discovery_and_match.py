"""Parse fetched Telegram messages, save jobs to DB, match to active resume.

Reads telegram_messages.txt (produced by a fetch run with limit=5/channel).
Filters job-like messages, sends up to MAX_PARSE to Gemini, saves, then matches.
"""
import sys
sys.path.insert(0, ".")

from app.core.database import SessionLocal
from app.models.job import Job
from app.models.profile import UserProfile
from app.services.job_matcher import JobMatcher
from app.services.job_parser import JobParser

MAX_PARSE = 25

KEYWORDS = [
    "hiring", "apply", "job", "opening", "off campus", "off-campus",
    "drive", "fresher", "developer", "engineer", "vacancy", "walk-in", "walkin",
    "backend", "java", "software", "analyst", "internship",
]


def load_blocks(path="telegram_messages.txt"):
    text = open(path, encoding="utf-8").read()
    blocks = []
    for chunk in text.split("=" * 60):
        chunk = chunk.strip()
        if not chunk:
            continue
        lines = chunk.splitlines()
        header = lines[0] if lines else ""
        body = "\n".join(lines[1:]).strip()
        if len(body) < 80:  # skip tiny non-job chatter
            continue
        low = body.lower()
        if not any(k in low for k in KEYWORDS):
            continue
        blocks.append((header, body))
    return blocks


def existing_keys(db):
    keys = set()
    for job in db.query(Job).all():
        keys.add(((job.company_name or "").strip().lower(), (job.job_title or "").strip().lower()))
    return keys


def main():
    blocks = load_blocks()
    print(f"Job-like blocks: {len(blocks)}")

    parser = JobParser()
    matcher = JobMatcher()
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.is_active == True).first()
        if not profile:
            print("No active resume profile. Upload resume first.")
            return

        resume_profile = {
            "name": profile.name,
            "headline": profile.headline,
            "experience_years": profile.experience_years,
            "experience_level": profile.experience_level,
            "skills": profile.skills,
            "experience": profile.experience,
            "projects": profile.projects,
            "education": profile.education,
            "certifications": profile.certifications,
        }

        seen = existing_keys(db)
        saved = 0
        results = []

        for header, body in blocks[:MAX_PARSE]:
            try:
                parsed = parser.parse_job_text(body[:4000])
            except Exception as exc:
                print(f"Parse failed [{header}]: {exc}")
                continue

            company = (parsed.get("company_name") or "Unknown").strip()
            title = (parsed.get("job_title") or "Unknown Role").strip()
            if company.lower() in ("unknown", "null", "") or title.lower() in ("unknown", "null", ""):
                print(f"Skip unparsed [{header}]")
                continue

            key = (company.lower(), title.lower())
            if key in seen:
                print(f"Skip duplicate: {company} - {title}")
                continue
            seen.add(key)

            parsed["company_name"] = company
            parsed["job_title"] = title
            parsed["source"] = "telegram"
            parsed.setdefault("job_description", body[:4000])

            job = Job(**parsed)
            db.add(job)
            db.commit()
            db.refresh(job)
            saved += 1

            try:
                match = matcher.match_resume_to_job(
                    resume_profile,
                    {
                        "company_name": job.company_name,
                        "job_title": job.job_title,
                        "location": job.location,
                        "experience_required": job.experience_required,
                        "job_description": job.job_description,
                        "required_skills": job.required_skills,
                    },
                )
                job.match_percentage = match.get("match_percentage")
                job.resume_match_notes = match.get("match_notes")
                db.commit()
                results.append((job.match_percentage or 0, job.id, company, title, match.get("match_level"), match.get("is_eligible")))
                print(f"Saved #{job.id} match={job.match_percentage}% {company} - {title}")
            except Exception as exc:
                print(f"Match failed for #{job.id}: {exc}")

        results.sort(reverse=True)
        print(f"\nSaved {saved} new jobs. Top matches:")
        for pct, jid, comp, title, level, elig in results[:10]:
            print(f"  #{jid} {pct}% [{level}] eligible={elig} {comp} - {title}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
