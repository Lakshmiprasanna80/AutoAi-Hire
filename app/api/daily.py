"""Cloud cron trigger endpoint.

An external cron service (cron-job.org free, Railway Cron, GitHub Actions
schedule, etc.) calls POST /api/v1/daily/run every day at 07:00 IST.
Because the server runs in the cloud, this works even when your PC is OFF.

Optional protection: set DAILY_TRIGGER_SECRET in .env and send header
X-Trigger-Secret with the same value.
"""
import os
import threading

from fastapi import APIRouter, Header, HTTPException, status

from app.services.daily_runner import DailyRunner

router = APIRouter(prefix="/daily")

_running = False
_lock = threading.Lock()


def _run_bg(fetch: bool):
    global _running
    try:
        DailyRunner().run(fetch_telegram=fetch)
    except Exception as exc:  # noqa: BLE001
        print(f"[daily-bg] failed: {exc}")
    finally:
        with _lock:
            _running = False


@router.post("/run")
async def run_daily(
    fetch: bool = False,
    x_trigger_secret: str | None = Header(default=None),
):
    secret = os.getenv("DAILY_TRIGGER_SECRET", "")
    if secret and x_trigger_secret != secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad trigger secret")

    global _running
    with _lock:
        if _running:
            return {"status": "already_running"}
        _running = True

    # Run in a thread so the cron caller gets an immediate 202, not a timeout.
    threading.Thread(target=_run_bg, args=(fetch,), daemon=True).start()
    return {"status": "started", "fetch_telegram": fetch,
            "note": "Pipeline running in background: match -> tailored resume -> dated folder -> email"}
