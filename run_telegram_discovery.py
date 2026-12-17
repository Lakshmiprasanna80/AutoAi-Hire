"""Run Telegram job discovery once.

Usage (from the AI agent folder):
    python run_telegram_discovery.py

FIRST RUN: Telethon will print a prompt in the terminal:
  - Enter your phone number (with +91 country code)
  - Telegram sends a login code inside your Telegram app - copy it into terminal
That creates autohire_session.session so later runs need no login.

IMPORTANT: You must have JOINED the job channels in Telegram first,
otherwise messages cannot be read and those channels are skipped.
"""
import asyncio
import sys

sys.path.insert(0, ".")

from app.core.database import SessionLocal
from app.models.job import Job
from app.services.job_parser import JobParser
from app.services.telegram_client import TelegramJobCollector, get_channels_from_env


async def main():
    collector = TelegramJobCollector()
    if not collector.is_configured():
        print("TELEGRAM_API_ID / TELEGRAM_API_HASH missing in .env")
        print("Get them: https://my.telegram.org/apps")
        return

    channels = get_channels_from_env()
    print(f"Fetching from {len(channels)} channels...")

    messages = await collector.fetch_recent_messages(channels=channels, limit_per_channel=20)
    print(f"\nTotal raw messages fetched: {len(messages)}")

    parser = JobParser()
    db = SessionLocal()
    saved = 0

    try:
        for item in messages:
            try:
                parsed = parser.parse_job_text(item["message"])
            except Exception as exc:
                print(f"Parse failed (channel {item['channel']}): {exc}")
                continue

            job = Job(**parsed)
            db.add(job)
            db.commit()
            db.refresh(job)
            saved += 1
            print(f"Saved job #{job.id}: {job.company_name} - {job.job_title} (via @{item['channel']})")
    finally:
        db.close()

    print(f"\nDone. Jobs saved to database: {saved}")
    print("Now run: POST /api/v1/match/all  (or check GET /api/v1/jobs/)")


if __name__ == "__main__":
    asyncio.run(main())
