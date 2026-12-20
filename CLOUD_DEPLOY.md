# Make AutoHire run at 7 AM even when your PC is OFF

Your laptop should **not** run the agent. The app runs on a free cloud server,
and a free cron service wakes it every morning at 7:00 AM IST.

```
cron-job.org (7:00 AM IST)  --POST-->  Railway app  --daily/run-->  Telegram fetch
                                                                  -> AI match
                                                                  -> tailored resume PDF
                                                                  -> dated folder (day backup copy also emailed)
                                                                  -> 7 AM email to you
```

## Part A — Deploy the app on Railway (free tier, ~10 min)

1. Create account at https://railway.app (login with GitHub).
2. **New Project → Deploy from GitHub repo** — push this folder to a GitHub repo first
   (`git init`, commit, push). Railway auto-detects the `Procfile`/`railway.toml`.
3. Add a **PostgreSQL** service in Railway; copy its `DATABASE_URL` into app variables.
4. In Railway → your app → **Variables**, set:
   - `GEMINI_API_KEY`, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`
   - `REPORT_EMAIL_TO`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`
   - `DAILY_TRIGGER_SECRET` (any random secret you choose)
   - `DATABASE_URL` (from the PostgreSQL service — Railway usually fills this)
5. Railway gives you a public URL like `https://autohire-production.up.railway.app`.
6. Upload your resume + run `python run_daily.py --fetch` **on the cloud server shell**
   once (Railway terminal) so Telegram session + profile exist there.
   - Note: Telegram session file (`autohire_session.session`) must be present on the
     server. Copy it via Railway's file/volume or log in once from the server shell.

> Free Railway usage is usage-based; this app sleeps when idle and wakes on the
> cron call, so daily cost is tiny. Render/Fly.io work the same way.

## Part B — Free 7 AM scheduler (cron-job.org)

1. Create account at https://cron-job.org (free).
2. **Create cronjob:**
   - URL: `https://YOUR-APP.up.railway.app/api/v1/daily/run?fetch=true`
   - Method: **POST**
   - Schedule: **Every day at 07:00**, timezone **Asia/Kolkata**
   - Header: `X-Trigger-Secret: <your DAILY_TRIGGER_SECRET>`
3. Enable it. Done — your PC can stay OFF forever.

## Part C — Local alternative (PC must stay ON — not recommended)

`python run_daily.py` once, or keep `uvicorn app.main:app` running and call
`POST /api/v1/daily/run?fetch=true` at 7 AM from Windows Task Scheduler.
This stops working when the PC sleeps/shuts down — that's why Part A+B exist.

## What you receive every morning at 7 AM

Email: `AutoHire AI - Daily Job Opportunities (YYYY-MM-DD)` with every ≥70% match,
its apply link, and its tailored resume PDF attached.

Folders (on the server; a copy of the report is also saved every run):
```
Job_Opportunities/YYYY-MM-DD/Company_Name/
  Job_Description.txt
  Customized_Resume.pdf
  job_details.json      <- date, time, company, role, match%, link, ATS keywords
Daily_Reports/YYYY-MM-DD_HH-MM-SS_report.txt
```

## Update: built-in website and 7 AM scheduler

- The app now serves a website at `/` (upload resume, add jobs, see matches, "Run now").
- The app schedules the 7 AM run itself (`DAILY_RUN_HOUR`, `DAILY_RUN_MINUTE`, `TIMEZONE`), so cron-job.org is optional.
  Keep the service running (not sleeping) so the scheduler is alive at 7 AM.
- Telegram on the server: run `python telegram_login.py` once on your PC, then set the printed
  value as the `TELEGRAM_SESSION_STRING` variable in Railway.
- Email: set `REPORT_EMAIL_TO`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` (a Gmail app password).

## Naukri, Internshala and LinkedIn jobs

These sites email you job alerts. Create alerts on each site (set the alert email to your Gmail), and enable
IMAP in Gmail (Settings > Forwarding and POP/IMAP). The daily run reads those emails with the same
`GMAIL_ADDRESS` / `GMAIL_APP_PASSWORD`, pulls out the jobs, matches them to your resume and includes them in the 7 AM email.
`JOB_ALERT_SENDERS` (default `naukri.com,internshala.com,linkedin.com`) controls which senders are read.
