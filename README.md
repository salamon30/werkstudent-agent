# werkstudent-agent

Two-script toolkit for automating a working-student job search in Germany.

| Script | What it does |
|---|---|
| `job_search.py` | Scrapes LinkedIn, Indeed, StepStone and Glassdoor; deduplicates results; sends a daily HTML email digest via Gmail |
| `apply.py` | AI agent — reads a job posting (URL or pasted text), reads your profile, and writes a tailored German/English cover letter as Markdown and PDF |

---

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install requests beautifulsoup4 python-dotenv openai reportlab
cp .env.example .env          # fill in credentials
cp profile.example.md profile.md   # fill in your profile
cp applicant.example.json applicant.json   # name, city, e-mail, phone for the letter header
```

## Usage

**Daily digest** (or add to launchd / cron):
```bash
python job_search.py
```

**Write a cover letter:**
```bash
python apply.py
# paste a job URL or description when prompted
# or: python apply.py "https://…job-url…"
```

## Configuration

Edit the constants at the top of `job_search.py`:

| Variable | Default | Description |
|---|---|---|
| `CITIES` | München, Nürnberg, Erlangen… | Target cities |
| `SEEN_EXPIRY_DAYS` | 45 | Days before a seen listing reappears |
| `EXCLUDED_FIELDS` | law, finance, sales… | Domains to filter out |

## Files not tracked in git

| File | Why |
|---|---|
| `.env` | Gmail + NVIDIA API credentials |
| `applicant.json` | Your contact details for the letter header |
| `profile.md` | Personal CV data used by `apply.py` |
| `letters/` | Generated cover letters |
| `applications.csv` | Application tracker |
| `seen_jobs.json` | Dedup state |

## Stack

- Python 3.11+
- `beautifulsoup4`, `requests` — scraping
- `openai` client with NVIDIA NIM (Llama 3.2) — letter generation
- `reportlab` — cover-letter PDF
- Gmail SMTP — email delivery
- macOS `launchd` — daily scheduling
