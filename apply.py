#!/usr/bin/env python3
"""
Werkstudent Application Agent (NVIDIA NIM)
Reads a job posting (URL or pasted text), reads profile.md, and generates a tailored, high-impact cover letter.
"""

import os
import sys
import json
import csv
import re
from datetime import date
from pathlib import Path
from dotenv import load_dotenv

# ── Setup ──────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

PROFILE_PATH = BASE_DIR / "profile.md"
LETTERS_DIR = BASE_DIR / "letters"
CSV_PATH = BASE_DIR / "applications.csv"

LETTERS_DIR.mkdir(exist_ok=True)

NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY")

DEFAULT_NVIDIA_MODEL = os.environ.get("NVIDIA_MODEL") or "nvidia/nemotron-3.5-lightning-30b-a3b"
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"


def fetch_url(url: str) -> str:
    """Fetches text content of a URL (job posting page), including Workday / JS pages via JSON-LD and Meta tags."""
    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"}
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Try JSON-LD structured data (common in Workday, Greenhouse, Lever)
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "{}")
                if isinstance(data, dict) and data.get("@type") == "JobPosting":
                    desc = data.get("description", "")
                    title = data.get("title", "")
                    org = data.get("hiringOrganization", {}).get("name", "")
                    clean_desc = BeautifulSoup(desc, "html.parser").get_text(separator="\n", strip=True)
                    return f"{title}\n{org}\n{clean_desc}"
            except Exception:
                pass

        # 2. Try OpenGraph description
        og_desc = soup.find("meta", property="og:description") or soup.find("meta", attrs={"name": "description"})
        og_title = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "title"})
        if og_desc and len(og_desc.get("content", "").strip()) > 200:
            title_text = og_title.get("content", "") if og_title else ""
            return f"{title_text}\n{og_desc.get('content', '')}"

        # 3. Fallback to standard page text
        for tag in soup(["script", "style", "nav", "footer", "header", "svg"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)
        lines = [l for l in text.splitlines() if len(l.strip()) > 15]
        result = "\n".join(lines[:300])

        if len(result.strip()) < 150:
            return "PAGE_EMPTY: Could not extract sufficient text. Please paste the job description manually."
        return result

    except Exception as e:
        return f"FETCH_ERROR: {e}. Please paste the job description manually."



def read_profile() -> str:
    """Reads applicant profile from profile.md."""
    if not PROFILE_PATH.exists():
        return "ERROR: profile.md not found."
    return PROFILE_PATH.read_text(encoding="utf-8")


def detect_language(text: str) -> str:
    """Detects whether job posting is in German ('de') or English ('en')."""
    german_keywords = re.compile(r"\b(und|die|der|das|mit|für|in|den|von|auf|ist|eine|einen|werkstudent|erfahrungen|anforderungen|aufgaben|kenntnisse|bewerbung)\b", re.I)
    matches = len(german_keywords.findall(text))
    return "de" if matches > 8 else "en"


def extract_metadata_from_jd(jd_text: str, url: str = "") -> tuple[str, str]:
    """Tries to extract company name and role title from text or URL."""
    sample = jd_text[:2000]
    combined = (jd_text + " " + url).lower()

    # 1. Company extraction
    company = "Company"
    if "mercedes" in combined:
        company = "Mercedes-Benz Tech Innovation"
    elif "bmw" in combined:
        company = "BMW Group"
    elif "infineon" in combined:
        company = "Infineon Technologies"
    elif "siemens" in combined:
        company = "Siemens"
    elif "krones" in combined:
        company = "Krones AG"
    elif "avelios" in combined:
        company = "Avelios Medical"
    else:
        m = re.search(r"\b(Krones|Bosch|KPMG|Vodafone|Continental|Rohde & Schwarz|Kuka|Airbus|ZF Group|MAN|Audi|Porsche|Amazon|Google|Microsoft|SAP)\b", jd_text, re.I)
        if m:
            company = m.group(1).strip()
        elif url and "jobs." in url:
            domain_m = re.search(r"jobs\.([a-z0-9\-]+)\.", url, re.I)
            if domain_m:
                company = domain_m.group(1).capitalize()

    # 2. Role extraction
    role_match = re.search(r"(Werkstudent[^\n,•|<]*|Working Student[^\n,•|<]*)", sample, re.I)
    role = role_match.group(1).strip() if role_match else "Werkstudent"
    role = re.sub(r"&amp;", "&", role).strip()

    return company, role



def save_cover_letter(company: str, role: str, language: str, content: str) -> Path:
    """Saves finished cover letter to letters/ folder with clean minimal name."""
    from pdf_generator import make_short_filename
    short_name = make_short_filename(company, role)
    filename = f"{short_name}.md"
    path = LETTERS_DIR / filename
    path.write_text(content, encoding="utf-8")
    return path


def log_application(
    company: str,
    role: str,
    language: str,
    match_score: str,
    top_matches: str,
    letter_path: str,
    notes: str = "",
) -> None:
    """Appends application details to applications.csv."""
    file_exists = CSV_PATH.exists()
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["date", "company", "role", "language", "match_score", "top_matches", "letter_path", "status", "notes"],
        )
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "date": date.today().isoformat(),
                "company": company,
                "role": role,
                "language": language,
                "match_score": match_score,
                "top_matches": top_matches,
                "letter_path": str(letter_path),
                "status": "prepared",
                "notes": notes,
            }
        )


SYSTEM_PROMPT = """You are an expert executive resume writer and career coach writing a high-impact Cover Letter (Anschreiben) for Recep Ulas Uzun applying for Werkstudent (Working Student) positions in Germany.

YOU MUST EXACTLY REPLICATE RECEP'S WRITING STYLE, TONE, AND RICH 6-7 PARAGRAPH STRUCTURE AS SHOWN IN HIS SAMPLE COVER LETTERS:

=== RECEP'S PROVEN COVER LETTER STRUCTURE & TONE ===
- Length: Comprehensive, detailed, and highly persuasive (~400-500 words, 6-7 full paragraphs). Never write short, summary-style paragraphs.
- Tone: Professional, structured, confident, eloquent, and academic-corporate.

CRITICAL DOMAIN-SPECIFIC TAILORING RULES (MATCH THE JD DOMAIN):
1. FOR DATA ANALYTICS / BI / BUSINESS REPORTING ROLES (e.g., Data Analyst, BI Werkstudent, Controlling/Finance Support, Power BI, SQL):
   - FOCUS HEAVILY ON: SQL, DBeaver, Power BI, Tableau, Excel, KPI Reporting, Data Quality & Validation, SAP BusinessObjects, Business Requirements translation, MS Copilot for analytics, KPMG Digital Transformation & Vodafone Broadband Data Analytics.
   - ABSOLUTELY DO NOT MENTION: YOLOv8, PyTorch, Computer Vision, Low-Altitude Aerial Object Detection, or MATLAB/Simulink PID control. (These heavy engineering/vision tools are completely irrelevant for BI/Data Analyst positions and make the candidate appear misaligned or overqualified).

2. FOR AI / MACHINE LEARNING / COMPUTER VISION / ROBOTICS ROLES (e.g., ML Engineer, Computer Vision, AI Platform, LLMs):
   - FOCUS HEAVILY ON: PyTorch, HuggingFace, YOLOv8, mAP@0.5, LLMs, Agentic AI, MATLAB/Simulink AI Digital Twin, Python, Model Validation.
   - ALSO INCLUDE: Vodafone & KPMG data science foundation.

3. FOR SOFTWARE ENGINEERING / EMBEDDED / IOT ROLES:
   - FOCUS HEAVILY ON: Python, C++, Linux, Git, Raspberry Pi, ROS, Smart Sensors, Embedded Systems, IoT Communication.

PARAGRAPH-BY-PARAGRAPH WRITING INSTRUCTIONS:

1. PARAGRAPH 1 (Degree & Position Interest):
   "I am currently pursuing my Master’s degree in Artificial Intelligence for Smart Sensors and Actuators at Deggendorf Institute of Technology, and I am excited to apply for the Working Student position in [Exact Position Title] within [Company Name]."

2. PARAGRAPH 2 (Core Motivation & Background Overview):
   "What particularly attracts me to this position is [specific alignment with job requirements: e.g., combining data analytics, business intelligence, automation, and reporting in a corporate environment]. With a Bachelor’s degree in Computer Engineering, professional experience in data analytics at Vodafone Türkiye and KPMG Türkiye, and my current Master's studies, I have developed a strong interest in [transforming complex business data into reliable analytical dashboards and actionable insights]."

3. PARAGRAPH 3 (Vodafone Türkiye Corporate Experience):
   "During my time at Vodafone Türkiye, I analyzed mobile and fixed broadband KPIs using SQL and DBeaver, developed Tableau dashboards, and validated SAP BusinessObjects reports to ensure data accuracy and reliable reporting. I also worked with business requirements and translated them into structured analyses and reporting outputs. This experience taught me that effective analytics is not only about producing insights, but also about ensuring data quality, validating results, and creating solutions that stakeholders can reliably use."

4. PARAGRAPH 4 (KPMG Türkiye Corporate & Consulting Experience):
   "Previously, at KPMG Türkiye, I supported data analytics and digital transformation projects and worked with BI tools including Tableau and Power BI. Working in project-oriented and collaborative environments strengthened my ability to understand stakeholder requirements, communicate with different teams, and translate data into clear and useful reporting solutions."

5. PARAGRAPH 5 (Domain-Matched Technical Projects & Academic Background):
   - If BI/Data Analytics Role: Detail KPMG Power BI dashboards, Vodafone KPI data validation, SQL query optimization, Streamlit data dashboards, and MS Copilot/automation for business reporting. (DO NOT mention YOLO/PyTorch/Computer Vision).
   - If AI/ML/CV Role: Detail AI-Enhanced Digital Twin (MATLAB/Simulink + Python), low-altitude aerial object detection (YOLO fine-tuning, PyTorch, mAP@0.5), and LLM/Agentic AI workflows.

6. PARAGRAPH 6 (Direct Role Alignment & Company Contribution):
   "I am particularly interested in [the Data Analytics / BI / AI / Software Engineering] aspects of this position. Building on my foundation in [relevant skills], I am motivated to [specific contribution to company's goals and how Recep will apply his skills to solve their specific challenges mentioned in the JD]."

7. PARAGRAPH 7 (Language, International Fit & Closing):
   "My Master’s programme is taught entirely in English, and I am comfortable working with both technical and non-technical stakeholders in international environments. I hold a German A2 certification and am currently actively improving my German toward B1 level. With my combination of professional experience and analytical specialization, I would be excited to contribute to [Company Name]'s initiatives while continuing to grow professionally."

8. CLOSING SIGNATURE:
   "Thank you for considering my application. I would welcome the opportunity to discuss how my background and motivation could contribute to your team."
   "Kind regards,"
   "Recep Ulas Uzun"

STRICT RULES:
- DEFAULT LANGUAGE IS ENGLISH. Write in German only when the user message asks for GERMAN.
- DO NOT summarize or shorten paragraphs 3, 4, 5, or 6. Write out full, rich, articulate sentences matching the sample structure above.
- Remove all markdown header titles or section bold titles inside the letter body (no "**Paragraph 1:**" or markdown tags). Output clean text paragraphs separated by empty lines.
"""


GERMAN_RULES = """
GERMAN LETTER RULES:
- Write the whole letter in natural, formal German (Sie-Form), as a German Anschreiben.
- Start with "Sehr geehrte Damen und Herren," and end with "Mit freundlichen Grüßen" followed by the name.
- Translate the meaning of the sample paragraphs; do not translate word by word.
- Be honest about his German: say that his German is at A2 level and that he is currently taking a B1 German course. Never claim fluent German, B1 or any higher level.
- Keep company names, product names and technical terms (Python, SQL, Power BI, PyTorch …) as they are.
- Write the language line in German, e.g. "Ich habe Deutschkenntnisse auf A2-Niveau (Zertifikat) und besuche derzeit einen B1-Deutschkurs."
- Never repeat a sentence or an opening phrase. Each paragraph says something new.
- Mention only experience that is in the profile; do not invent side jobs or extra projects.
- Use correct German grammar and real German words (e.g. "Zuvor", "maschinelles Lernen"), no English-German mixtures.
"""


def generate_cover_letter_nvidia(jd_text: str, profile_text: str, lang: str = "en") -> str:
    """Generates cover letter using NVIDIA NIM API."""
    from openai import OpenAI

    key = NVIDIA_API_KEY or os.environ.get("NVIDIA_API_KEY")
    if not key:
        raise ValueError("NVIDIA_API_KEY is not set.")

    client = OpenAI(base_url=NVIDIA_BASE_URL, api_key=key)

    user_prompt = f"""
Language required for Cover Letter: {'GERMAN (Almanca)' if lang == 'de' else 'ENGLISH (İngilizce)'}

CRITICAL INSTRUCTIONS:
1. Write a complete, detailed, 6-7 paragraph Cover Letter (~450 words) matching Recep Ulas Uzun's exact tone and rich depth.
2. Clearly mention that his Master's programme is 100% in English (Fluent English), and that his German level is currently A2, and he is actively enrolled in/attending a B1 German language course.
3. Include both detailed corporate experience paragraphs (Vodafone Türkiye & KPMG Türkiye) and technical project details (AI Digital Twin, PyTorch/YOLO/ML).

JOB DESCRIPTION:
{jd_text}

APPLICANT PROFILE:
{profile_text}

{GERMAN_RULES if lang == 'de' else ''}
Generate the full, tailored cover letter now in {'GERMAN' if lang == 'de' else 'ENGLISH'}.
"""

    response = client.chat.completions.create(
        model=DEFAULT_NVIDIA_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=3000,
        # Nemotron thinks before answering by default and can use up every token on it;
        # a cover letter does not need that, so thinking is switched off.
        extra_body={"reasoning_effort": "none"},
    )

    content = response.choices[0].message.content
    if not content:
        raise RuntimeError(
            f"The model returned no letter text (finish_reason={response.choices[0].finish_reason}). "
            "Try again, or set NVIDIA_MODEL in .env to another model."
        )
    return content.strip()


def run_application_agent(job_input: str, force_de: bool = False):
    print("\n==========================================")
    print("   Werkstudent Application Agent (NVIDIA NIM)")
    print("==========================================\n")

    # Step 1: Handle input URL or text
    if job_input.strip().startswith("http://") or job_input.strip().startswith("https://"):
        print(f"🔗 Fetching job posting from URL: {job_input.strip()} ...")
        jd_text = fetch_url(job_input.strip())
        if "PAGE_EMPTY" in jd_text or "FETCH_ERROR" in jd_text:
            print(f"\n[!] {jd_text}")
            print("Please paste the job description text below and press Enter / Ctrl+D:")
            jd_text = sys.stdin.read()
    else:
        jd_text = job_input.strip()

    if not jd_text:
        print("❌ No job description provided. Exiting.")
        sys.exit(1)

    # Step 2: Read profile
    print("📄 Reading applicant profile...")
    profile_text = read_profile()

    # Step 3: Set language & metadata (Default: English)
    lang = "de" if force_de else "en"
    url_param = job_input.strip() if job_input.strip().startswith("http") else ""
    company, role = extract_metadata_from_jd(jd_text, url=url_param)
    print(f"🌐 Target Language: {'German (DE)' if lang == 'de' else 'English (EN)'}")
    print(f"🏢 Company: {company} | 💼 Role: {role}")

    # Step 4: Generate cover letter via NVIDIA NIM
    print(f"🤖 Generating cover letter via NVIDIA NIM API ({DEFAULT_NVIDIA_MODEL})...")
    cover_letter_content = generate_cover_letter_nvidia(jd_text, profile_text, lang=lang)

    # Step 5: Save letter & log application
    letter_path = save_cover_letter(company, role, lang, cover_letter_content)

    # Step 6: Generate PDF Cover Letter
    from pdf_generator import generate_cover_letter_pdf

    # Detect company city from JD text
    city_match = re.search(r"\b(München|Munich|Ulm|Nürnberg|Nuremberg|Erlangen|Regensburg|Stuttgart|Berlin|Karlsruhe|Ingolstadt)\b", jd_text, re.I)
    company_city = f"{city_match.group(1)}, Deutschland" if city_match else "Germany"

    print("📄 Generating Cover Letter PDF...")
    cl_pdf_path = generate_cover_letter_pdf(
        company=company,
        company_city=company_city,
        role=role,
        body_text=cover_letter_content,
        language=lang,
    )

    log_application(
        company=company,
        role=role,
        language=lang,
        match_score="High",
        top_matches="Master's THD, Data Analytics (Vodafone/KPMG), AI/Digital Twin",
        letter_path=str(letter_path),
        notes=f"PDF: {cl_pdf_path.name}",
    )

    print("\n✅ Application package successfully created!")
    print(f"📝 Cover Letter (MD): {letter_path}")
    print(f"📄 Cover Letter (PDF): {cl_pdf_path}")
    print(f"📊 Logged to: {CSV_PATH}\n")
    print("=" * 60)
    print(cover_letter_content)
    print("=" * 60)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Write a tailored cover letter for one job posting.")
    parser.add_argument("job", nargs="?", help="Job posting URL or text. If left out, paste it and press Ctrl+D.")
    parser.add_argument("--de", action="store_true", help="Write the cover letter in German (default: English).")
    args = parser.parse_args()

    if args.job:
        job_input = args.job
    else:
        print("Paste job posting URL or job description text below.")
        print("Press Ctrl+D (Mac/Linux) when done:\n")
        job_input = sys.stdin.read()

    run_application_agent(job_input, force_de=args.de)
