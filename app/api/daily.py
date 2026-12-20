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

from app.services import scheduler

router = APIRouter(prefix="/daily")

@router.post("/run")
async def run_daily(
    fetch: bool = False,
    x_trigger_secret: str | None = Header(default=None),
):
    secret = os.getenv("DAILY_TRIGGER_SECRET", "")
    if secret and x_trigger_secret != secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad trigger secret")

    if scheduler.is_running():
        return {"status": "already_running"}

    # Run in a thread so the caller gets an immediate response, not a timeout.
    threading.Thread(target=scheduler.run_pipeline, kwargs={"fetch": fetch, "source": "api"}, daemon=True).start()
    return {"status": "started", "fetch_telegram": fetch,
            "note": "Pipeline running in background: match -> tailored resume -> dated folder -> email"}
