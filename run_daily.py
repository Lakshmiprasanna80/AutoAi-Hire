"""Run the full daily pipeline ONCE, right now (for testing).

Usage:
    python run_daily.py                 # match + tailored resumes + folders + email draft (no new Telegram fetch)
    python run_daily.py --fetch         # also fetch fresh Telegram posts first
    python run_daily.py --no-email      # skip email step

For automatic 7 AM daily running, see CLOUD_DEPLOY.md (keep PC OFF proof).
"""
import sys

sys.path.insert(0, ".")

from app.services.daily_runner import DailyRunner


def main():
    fetch = "--fetch" in sys.argv
    send_email = "--no-email" not in sys.argv
    result = DailyRunner().run(fetch_telegram=fetch, send_email=send_email)
    print("\n--- RESULT ---")
    for k, v in result.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
