# AutoHire AI - Phase 1: Resume Parser

## Setup
```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

## Run the API
```bash
uvicorn app.main:app --reload
```

## Test upload
```bash
curl -X POST "http://localhost:8000/api/v1/upload-resume" \
  -F "file=@C:/Users/chint/Downloads/ATS_prasanna_resume_.pdf"
```

## Endpoints
- `GET /` — health check
- `POST /api/v1/upload-resume` — upload PDF/DOCX → structured JSON profile
- `GET /api/v1/profiles` — list stored profiles

## Notes
- Your resume shows **2 years Java Backend experience**, not fresher.
- The parser extracts: skills, experience, projects, education, certifications, links.
- Set `DATABASE_URL` to PostgreSQL for production (Railway/Render).
