"""In-app scheduler: runs the daily pipeline every day at DAILY_RUN_HOUR:DAILY_RUN_MINUTE (TIMEZONE)."""
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import settings

_scheduler: BackgroundScheduler | None = None
_lock = threading.Lock()
_running = False
last_run: dict = {"status": "never", "started_at": None, "result": None}


def is_running() -> bool:
    return _running


def run_pipeline(fetch: bool = True, source: str = "manual") -> bool:
    """Run the daily pipeline in the calling thread. Returns False if one is already running."""
    global _running
    from app.services.daily_runner import DailyRunner

    with _lock:
        if _running:
            return False
        _running = True
    last_run.update(status="running", started_at=datetime.utcnow().isoformat(timespec="seconds") + "Z",
                    source=source, result=None)
    try:
        result = DailyRunner().run(fetch_telegram=fetch)
        last_run.update(status=result.get("status", "completed"), result=result)
    except Exception as exc:  # noqa: BLE001
        print(f"[daily] failed: {exc}")
        last_run.update(status="failed", result={"detail": str(exc)})
    finally:
        with _lock:
            _running = False
    return True


def start() -> None:
    global _scheduler
    if _scheduler:
        return
    _scheduler = BackgroundScheduler(timezone=settings.TIMEZONE)
    _scheduler.add_job(
        run_pipeline,
        CronTrigger(hour=settings.DAILY_RUN_HOUR, minute=settings.DAILY_RUN_MINUTE, timezone=settings.TIMEZONE),
        kwargs={"fetch": True, "source": "scheduler"},
        id="daily_run", replace_existing=True, misfire_grace_time=3600, coalesce=True,
    )
    _scheduler.start()
    print(f"[scheduler] daily run at {settings.DAILY_RUN_HOUR:02d}:{settings.DAILY_RUN_MINUTE:02d} {settings.TIMEZONE}")


def stop() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def next_run_time() -> str | None:
    if not _scheduler:
        return None
    job = _scheduler.get_job("daily_run")
    return job.next_run_time.isoformat() if job and job.next_run_time else None
