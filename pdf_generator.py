#!/usr/bin/env python3
"""
PDF Generator for Werkstudent Application Agent
Generates professional cover letter PDFs matching existing Infineon/Avelios format.
"""

import os
import re
import textwrap
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, black, white
from reportlab.pdfgen import canvas

# ── Constants ──────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
LETTERS_DIR = BASE_DIR / "letters"
LETTERS_DIR.mkdir(exist_ok=True)

LINK_BLUE = HexColor("#0000EE")
BLACK = black

# Applicant info: read from applicant.json (not tracked in git).
# Copy applicant.example.json to applicant.json and fill in your details.
import json

_APPLICANT_FILE = BASE_DIR / "applicant.json"
if not _APPLICANT_FILE.exists():
    _APPLICANT_FILE = BASE_DIR / "applicant.example.json"
APPLICANT = json.loads(_APPLICANT_FILE.read_text(encoding="utf-8"))


def _clean_role(role: str) -> str:
    """Remove (d/m/w/x), (m/w/d), (m/f/d) and similar gender notations from role."""
    role = re.sub(r"\s*\([dmwxfDMWXF/]+\)\s*", " ", role)
    return role.strip()


def _sanitize_text(text: str) -> str:
    """Replace the Turkish letters the built-in Times font can't render.
    ü, ö, ç, ä and ß are in the font, so German and "Türkiye" stay as they are."""
    replacements = {"ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G", "ı": "i", "İ": "I"}
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


GERMAN_MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
                 "August", "September", "Oktober", "November", "Dezember"]


def _letter_date(language: str = "en") -> str:
    """Today's date as written in a letter: '25 December 2026' or '25. Dezember 2026'."""
    today = date.today()
    if language == "de":
        return f"{today.day}. {GERMAN_MONTHS[today.month - 1]} {today.year}"
    return today.strftime("%d %B %Y")


def make_short_filename(company: str, role: str) -> str:
    """Generates clean minimal filename like 2026-10-03_Siemens_AiAgents or 2026-10-03_AiAgents."""
    c = re.sub(r"\b(GmbH|AG|SE|Inc|Holding|Co|KG|Deutschland|Germany|Tech|Innovation)\b", "", company, flags=re.I)
    c_clean = re.sub(r"[^\w]", "", c).strip()[:15]

    if not c_clean or c_clean.lower() == "company":
        c_prefix = ""
    else:
        c_prefix = f"{c_clean}_"

    r = re.sub(r"\b(Werkstudent|Working Student|all genders|mwd|wmd|dmdx|dmwx)\b", "", role, flags=re.I)
    r_words = [w for w in re.findall(r"\w+", r) if len(w) > 1]
    r_clean = "".join(w.capitalize() for w in r_words[:2])[:15] if r_words else "Werkstudent"

    return f"{date.today()}_{c_prefix}{r_clean}"


def generate_cover_letter_pdf(
    company: str,
    company_city: str,
    role: str,
    body_text: str,
    output_path: str | Path | None = None,
    applicant_city: str | None = None,
    language: str = "en",
) -> Path:
    """
    Generates a professional cover letter PDF matching the Infineon/Avelios format.
    """
    role = _clean_role(role)

    short_name = make_short_filename(company, role)
    if output_path is None:
        output_path = LETTERS_DIR / f"{short_name}.pdf"
    output_path = Path(output_path)

    c = canvas.Canvas(str(output_path), pagesize=A4)
    page_w, page_h = A4
    margin = 22 * mm
    usable_w = page_w - 2 * margin

    c.setLineWidth(0.5)

    # Extract custom salutation if present in body_text
    custom_salutation = None
    for line in body_text.strip().splitlines():
        s_lower = line.strip().lower()
        if s_lower.startswith(("dear ", "sehr geehrte")):
            custom_salutation = line.strip()
            break

    sender_city = applicant_city if applicant_city else APPLICANT["city"]
    if language == "de":
        sender_city = sender_city.replace("Germany", "Deutschland")

    def draw_page(c_obj, start_y=None):
        y = start_y if start_y else page_h - margin

        # ── Sender Block (Top Left) ──
        c_obj.setFont("Times-Roman", 10.5)
        c_obj.setFillColor(BLACK)
        c_obj.drawString(margin, y, sender_city)
        y -= 14

        c_obj.setFillColor(LINK_BLUE)
        c_obj.drawString(margin, y, APPLICANT["email"])
        y -= 14

        c_obj.setFillColor(BLACK)
        c_obj.drawString(margin, y, APPLICANT["phone"])

        # ── Recipient Block (Top Right) ──
        right_x = page_w - margin
        ry = page_h - margin
        c_obj.setFont("Times-Bold", 10.5)
        c_obj.drawRightString(right_x, ry, company)
        ry -= 14
        c_obj.setFont("Times-Roman", 10.5)
        c_obj.drawRightString(right_x, ry, company_city)

        # ── Date ──
        y -= 22
        c_obj.setFont("Times-Roman", 10.5)
        c_obj.drawString(margin, y, _letter_date(language))

        # ── Subject ──
        y -= 22
        c_obj.setFont("Times-Bold", 10.5)
        role_lower = role.lower()
        if language == "de":
            if role_lower.startswith(("bewerbung", "application for")):
                subject_text = f"Betreff: {role}"
            elif role_lower.startswith(("werkstudent", "praktikant", "praktikum", "working student", "intern", "abschlussarbeit", "masterarbeit", "thesis")):
                subject_text = f"Betreff: Bewerbung als {role}"
            else:
                subject_text = f"Betreff: Bewerbung als Werkstudent – {role}"
        elif role_lower.startswith("application for"):
            subject_text = f"Subject: {role}"
        elif role_lower.startswith(("working student", "master student", "master thesis", "master's thesis", "bachelor thesis", "thesis", "intern", "internship", "praktikant", "praktikum", "werkstudent")):
            subject_text = f"Subject: Application for {role}"
        else:
            subject_text = f"Subject: Application for Working Student - {role}"

        if c_obj.stringWidth(subject_text, "Times-Bold", 10.5) > usable_w:
            parts = textwrap.wrap(subject_text, width=80)
            for part in parts:
                c_obj.drawString(margin, y, part)
                y -= 14
        else:
            c_obj.drawString(margin, y, subject_text)

        # ── Salutation ──
        y -= 20
        c_obj.setFont("Times-Roman", 10.5)
        default_sal = "Sehr geehrte Damen und Herren," if language == "de" else f"Dear {company} Recruiting Team,"
        sal_text = custom_salutation if custom_salutation else default_sal
        c_obj.drawString(margin, y, sal_text)

        y -= 18
        return y

    # Clean up body text
    clean_body = _sanitize_text(body_text.strip())
    clean_body = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean_body)
    clean_body = re.sub(r"\*([^*]+)\*", r"\1", clean_body)
    clean_body = re.sub(r"^\s*[-•]\s*", "", clean_body, flags=re.MULTILINE)
    clean_body = re.sub(r"\s*\([dmwxfDMWXF/]+\)\s*", " ", clean_body)

    # Remove header lines if included in body_text
    lines = clean_body.splitlines()
    body_lines = []
    for line in lines:
        stripped = line.strip()
        s_lower = stripped.lower()
        # Skip pure header/salutation lines (draw_page already renders them)
        if s_lower.startswith(("subject:", "betreff:", "dear ", "sehr geehrte", "regensburg, germany", "regensburg / bayern", "nürnberg, germany", "nuremberg, germany", "nurnberg, germany")):
            continue
        if any(x and x.lower() in s_lower for x in [APPLICANT.get("email"), APPLICANT.get("phone")]):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            continue
        body_lines.append(stripped)

    # Remove closing signature lines
    final_lines = []
    for line in body_lines:
        if line.strip().lower().rstrip(",") in ["kind regards", "sincerely", "best regards",
                                                  "mit freundlichen grüßen", "mit freundlichen grussen",
                                                  "viele grüße", "beste grüße",
                                                  _sanitize_text(APPLICANT["name"]).lower()]:
            continue
        final_lines.append(line)

    # Group into paragraphs
    paragraphs = []
    current = []
    for line in final_lines:
        if line.strip() == "":
            if current:
                paragraphs.append(" ".join(current))
                current = []
        else:
            current.append(line)
    if current:
        paragraphs.append(" ".join(current))

    # Draw page 1
    y = draw_page(c)

    # Draw body paragraphs with justified text
    line_height = 14.5
    font_size = 10.5
    c.setFont("Times-Roman", font_size)
    c.setFillColor(BLACK)
    bottom_margin = margin + 20

    for para_text in paragraphs:
        words = para_text.split()
        lines_in_para = []
        current_line_words = []
        for word in words:
            test_line = " ".join(current_line_words + [word])
            if c.stringWidth(test_line, "Times-Roman", font_size) <= usable_w:
                current_line_words.append(word)
            else:
                if current_line_words:
                    lines_in_para.append(current_line_words)
                current_line_words = [word]
        if current_line_words:
            lines_in_para.append(current_line_words)

        for idx, line_words in enumerate(lines_in_para):
            if y < bottom_margin:
                c.showPage()
                c.setFont("Times-Roman", font_size)
                c.setFillColor(BLACK)
                y = page_h - margin

            is_last_line = (idx == len(lines_in_para) - 1)

            if is_last_line or len(line_words) <= 1:
                c.drawString(margin, y, " ".join(line_words))
            else:
                num_gaps = len(line_words) - 1
                if num_gaps > 0:
                    extra_space = (usable_w - sum(
                        c.stringWidth(w, "Times-Roman", font_size) for w in line_words
                    )) / num_gaps
                else:
                    extra_space = 0

                x = margin
                for word in line_words:
                    c.drawString(x, y, word)
                    x += c.stringWidth(word, "Times-Roman", font_size) + extra_space

            y -= line_height

        y -= 8

    # ── Closing ──
    if y < margin + 40:
        c.showPage()
        c.setFont("Times-Roman", font_size)
        c.setFillColor(BLACK)
        y = page_h - margin

    y -= 8
    c.drawString(margin, y, "Mit freundlichen Grüßen" if language == "de" else "Kind regards,")
    y -= 20
    c.setFont("Times-Bold", 10.5)
    c.drawString(margin, y, APPLICANT["name"])

    c.save()

    # Optional: copy the PDF to a synced folder (e.g. Google Drive), set in .env
    sync_dir = os.environ.get("COVER_LETTER_SYNC_DIR")
    if not sync_dir:
        return output_path
    gdrive_dir = Path(sync_dir).expanduser()
    try:
        gdrive_dir.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy2(output_path, gdrive_dir / output_path.name)
        print(f"  ☁️ Synced to Google Drive: {output_path.name}")
    except Exception:
        pass

    return output_path


if __name__ == "__main__":
    print("=== Test cover letter PDF ===")
    test_body = """
I am currently pursuing my Master's degree and I am excited to apply for the Working Student position in AI Engineering at Example GmbH.

This is a short sample paragraph so you can check the layout, fonts and page breaks of the generated PDF without calling the language model.

Thank you for considering my application. I would welcome the opportunity to discuss how my background could contribute to your team.
"""
    cl_path = generate_cover_letter_pdf(
        company="Example GmbH",
        company_city="München, Deutschland",
        role="Werkstudent (m/w/d) AI Engineering",
        body_text=test_body,
    )
    print(f"  Cover Letter PDF saved: {cl_path}")
