import os
from typing import List, Dict, Any

from dotenv import load_dotenv

load_dotenv()

TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0") or 0)
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")

# Your top Telegram job channels (from the list you shared)
DEFAULT_CHANNELS = [
    # 1-20: Top IT Jobs & Off-Campus Drives
    "job4fresherss",
    "freshershunt",
    "work4freshers",
    "seekeras",
    "foundthejob",
    "fresheroffcampus",
    "fresher_offcampus_drives",
    "offcampusjobupdateslive",
    "gocareers",
    "jobsandinternshipsupdates",
    "Freshers_Jobs4u",
    "offcampusjobs4u",
    "dot_aware",
    "job4softwaree",
    "Fresherjobsadda",
    "daily_jobupdates",
    "jobseekeras",
    "job4experince",
    "kickcharm",
    "placementkit",
    # 21-40: Internships & Student Opportunities
    "Nxthiring",
    "jobsinternshipsindia",
    "learnnew3",
    "jobs_and_internships_updates",
    "foundtheinternship",
    "internseeker",
    "cs_internships",
    "mentorsetu",
    "ThePlacementNetwork",
    "pheonix_071852",
    "getjobss",
    "freshersdunia",
    "campusdrivejobs",
    "TechProgramMind_official",
    "goyalarsh",
    "vijaykushal",
    "realgroupforprogrammer",
    "pythonboyz",
    "syntax_errore",
    "softwaredevelopers007",
    # 41-60: Software Developer & Programming Jobs
    "codingsolution_IT",
    "offcampusjobsupdatess",
    "ProgramRathod",
    "telugugyaan",
    "upskill_with_neha",
    "raunakyadush",
    "TechUprise_Updates",
    "Fresherslike",
    "ITReferral_Jobs",
    "placement_fellas",
    "VibrantMinds",
    "recruitebox",
    "meganaukri",
    "LMTPlacements",
    "placementdrive_pld",
    "jobcodeteam",
    "fresherjobinfo",
    "backdoorjobsind",
    "jobs4fresherdotcom",
    # 61-80: IT Referrals & MNC Hiring / Data Science & AI
    "jobupdates4",
    "ProfoundJobs",
    "get_joboffer",
    "akankshaBuchkeFreshersJobs",
    "ml_ds_ai_jobs",
    "jobs_SQL",
    "codewithrup",
    "arunchauhanofficial",
    "ml_jobs_kz",
    "jobstash",
    "qaconnect",
    "sapjobfresher",
    "sapjobsforall",
    "electronicsgeekchannel",
    "csvlsijobs",
    "Engineering_Govt_Private_Jobs",
    "ITJobs_updates4u",
    # 81-100: Remote Jobs & Location-Based Jobs
    "remotejobss",
    "Jobs204",
    "itfreelancers",
    "freshernow",
    "remotejobshg",
    "web3hiring",
    "cryptojobslist",
    "DeJob_Global",
    "HyderabadJobupdate",
    "BangaloreHiring",
    "telugujobupdates03",
    "Coimbatore_Jobs",
    "jobsstation_official",
    "seekerasjobs",
    "offcampusjobsindia_IT",
    "walkindrive",
    "httpsbd_jobs",
    "studymaterial_IT",
    "placementtolekerahenge",
    "seekerasjob",
]


class TelegramJobCollector:
    """Collect recent job messages from Telegram channels you have joined."""

    def __init__(self, api_id: int | None = None, api_hash: str | None = None):
        self.api_id = api_id if api_id is not None else TELEGRAM_API_ID
        self.api_hash = api_hash if api_hash is not None else TELEGRAM_API_HASH
        self.session_name = "autohire_session"

    def is_configured(self) -> bool:
        return bool(self.api_id and self.api_hash)

    async def fetch_recent_messages(
        self, channels: List[str] | None = None, limit_per_channel: int = 20
    ) -> List[Dict[str, Any]]:
        """Fetch recent messages from the given channels.

        NOTE: Telethon requires your Telegram account to have JOINED these
        channels/groups first. If a channel errors, we skip it and continue.
        On first run, Telethon will print a login prompt in the terminal
        asking for your phone number + the OTP code Telegram sends you.
        """
        channels = channels or DEFAULT_CHANNELS

        if not self.is_configured():
            raise RuntimeError(
                "Telegram API_ID / API_HASH not set in .env. "
                "Get them from https://my.telegram.org/apps"
            )

        from telethon import TelegramClient
        from telethon.sessions import StringSession

        results: List[Dict[str, Any]] = []

        # On a server there is no terminal for the login prompt, so use a saved session string
        # (TELEGRAM_SESSION_STRING, made by telegram_login.py) or the local session file.
        session_string = os.getenv("TELEGRAM_SESSION_STRING", "").strip()
        session = StringSession(session_string) if session_string else self.session_name
        client = TelegramClient(session, self.api_id, self.api_hash)
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            raise RuntimeError(
                "Telegram is not logged in on this server. Run telegram_login.py once on your PC "
                "and set the TELEGRAM_SESSION_STRING variable it prints."
            )

        try:
            for channel in channels:
                try:
                    messages = await client.get_messages(
                        channel, limit=limit_per_channel
                    )
                    for msg in messages:
                        text = (msg.text or "").strip()
                        if not text:
                            continue
                        results.append(
                            {
                                "channel": channel,
                                "message_id": msg.id,
                                "message": text,
                                "date": str(msg.date) if msg.date else None,
                            }
                        )
                    print(f"[Telegram] @{channel}: {len(messages)} messages")  # noqa: T201
                except Exception as exc:  # noqa: BLE001
                    # Channel not joined / private / invalid -> skip, don't crash
                    print(f"[Telegram] Skipping @{channel}: {exc}")  # noqa: T201
        finally:
            await client.disconnect()

        return results


def get_channels_from_env() -> List[str]:
    """Allow user to override channels via .env TELEGRAM_CHANNELS=chan1,chan2"""
    raw = os.getenv("TELEGRAM_CHANNELS", "").strip()
    if raw:
        return [c.strip().lstrip("@").replace("https://t.me/", "") for c in raw.split(",") if c.strip()]
    return DEFAULT_CHANNELS
