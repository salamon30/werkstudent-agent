# werkstudent-agent

![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)
![NVIDIA NIM](https://img.shields.io/badge/NVIDIA_NIM-Nemotron-76B900?logo=nvidia&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

My own job search, automated. Every morning one e-mail lists the new working-student, internship and junior roles that actually fit me, and for any posting I like, one command writes a tailored cover letter as Markdown and PDF.

| Script | What it does |
|---|---|
| `job_search.py` | Collects postings from 11 job boards, filters out what does not fit, removes duplicates and anything already sent, and e-mails a daily digest at 09:00 |
| `apply.py` | Reads one job posting (URL or pasted text) and my profile, writes a tailored cover letter in English (or German with `--de`), saves it as Markdown and PDF and logs the application |

---

## How it works

```mermaid
flowchart LR
    subgraph Daily digest
        A[11 job boards] --> B[Filter: student / junior,<br/>technical field, region]
        B --> C[Remove duplicates and<br/>postings already sent]
        C --> D[Sort into 5 sections]
        D --> E[HTML e-mail at 09:00]
    end
    subgraph Cover letter
        F[Job URL or text] --> G[Extract company, role, city]
        G --> H[LLM writes the letter<br/>from profile.md]
        H --> I[Markdown + PDF<br/>+ applications.csv]
    end
    E -. pick a posting .-> F
```

**1. Collect.** Germany (Bavaria): StepStone, Arbeitnow and XING. Remote: Remotive, RemoteOK, Jobicy, Himalayas, Working Nomads, We Work Remotely and Arbeitnow remote. Switzerland: jobs.ch and SwissDevJobs. If one board is down, the others still run.

**2. Filter.** Keep only titles that say student, intern, trainee or junior *and* name a technical field. Drop senior and lead roles and fields I do not work in (law, sales, finance and similar). Remote postings older than 30 days are skipped.

**3. Remember.** Every posting that was e-mailed is stored in `seen_jobs.json` for 45 days, so the digest only ever shows new postings. If a section has more than 25 new postings, the rest wait for the next day instead of being lost.

**4. Sort.** The e-mail has five sections, with the postings closest to AI, ML and data at the top of each:

| Section | What goes in |
|---|---|
| Germany, English | English-titled working-student and internship roles in Bavaria |
| Remote | Part-time and internship roles that can be done from Germany |
| Graduate / junior | Entry-level roles in data, AI or Python, Germany and remote |
| Switzerland | Anything that fits at least partly, with the posting's language shown |
| Germany, German | German-titled roles, only if they are directly in AI, ML or data (at most 5) |

**5. Write the letter.** `apply.py` reads the posting (it understands the structured job data that Workday, Greenhouse and Lever pages embed, and falls back to the page text), detects company, role and city, and asks an LLM on NVIDIA NIM to write the letter from `profile.md`. The result is saved to `letters/` as Markdown and as a PDF, and a row is added to `applications.csv`.

## Example

A cover-letter run:

```text
$ python apply.py "https://jobs.example.com/werkstudent-data-ai"
🔗 Fetching job posting from URL ...
📄 Reading applicant profile...
🌐 Target Language: English (EN)
🏢 Company: Example GmbH | 💼 Role: Werkstudent Data & AI
🤖 Generating cover letter via NVIDIA NIM API (nvidia/nemotron-3.5-lightning-30b-a3b)...
📄 Generating Cover Letter PDF...

✅ Application package successfully created!
📝 Cover Letter (MD): letters/2026-12-25_Example_DataAi.md
📄 Cover Letter (PDF): letters/2026-12-25_Example_DataAi.pdf
📊 Logged to: applications.csv
```

To check the PDF layout without calling the LLM, run `python pdf_generator.py`. It writes a short sample letter for "Example GmbH" to `letters/`.

To see the daily digest without sending it, run `DRY_RUN=1 python job_search.py`. It writes the HTML to `job_search_preview.html` and leaves `seen_jobs.json` unchanged.

---

## Setup

```bash
python -m venv venv && source venv/bin/activate
pip install requests beautifulsoup4 python-dotenv openai reportlab
cp .env.example .env                      # Gmail app password, NVIDIA API key
cp profile.example.md profile.md          # your CV as text, used for the letters
cp applicant.example.json applicant.json  # name, city, e-mail, phone for the letter header
```

## Usage

**Daily digest** (on macOS I run it with `launchd` at 09:00; cron works too):
```bash
python job_search.py
```

**Write a cover letter:**
```bash
python apply.py "https://…job-url…"
python apply.py --de "https://…job-url…"   # German letter (Anschreiben)
# or run python apply.py and paste the posting text, then Ctrl+D
```

## Configuration

Constants at the top of `job_search.py`:

| Variable | Default | Description |
|---|---|---|
| `CITIES` | München, Nürnberg, Regensburg, Erlangen… | Target cities |
| `SEEN_EXPIRY_DAYS` | 45 | Days before a posting that was already sent may appear again |
| `SECTION_LIMIT` | 25 | Postings per section per e-mail; the rest wait for the next day |
| `EXCLUDED_FIELDS` | law, finance, sales… | Fields to filter out |

Optional in `.env`:
- `COVER_LETTER_SYNC_DIR`: a folder (for example a synced Google Drive folder) that every cover-letter PDF is also copied to.
- `NVIDIA_MODEL`: the model on NVIDIA NIM (default `nvidia/nemotron-3.5-lightning-30b-a3b`).

With `--de` the letter is written in German, and the PDF uses a German date, "Betreff: Bewerbung als …", "Sehr geehrte Damen und Herren," and "Mit freundlichen Grüßen".

## Files not tracked in git

| File | Why |
|---|---|
| `.env` | Gmail and NVIDIA API credentials |
| `applicant.json` | Your contact details for the letter header |
| `profile.md` | Personal CV data used by `apply.py` |
| `letters/` | Generated cover letters |
| `applications.csv` | Application tracker |
| `seen_jobs.json` | Postings already sent |

## Stack

- Python 3.11+
- `requests`, `beautifulsoup4`: job boards and posting pages
- `openai` client with NVIDIA NIM (Nemotron): cover-letter text
- `reportlab`: cover-letter PDF
- Gmail SMTP: digest e-mail
- macOS `launchd`: daily schedule
