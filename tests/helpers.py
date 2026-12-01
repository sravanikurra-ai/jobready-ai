"""Sample resume text and builders that create real PDF/DOCX bytes for tests.
(All names and numbers below are made-up test data.)"""

import io

SAMPLE_RESUME_TEXT = """John Doe
john.doe@example.com | +91 98765 43210
linkedin.com/in/johndoe | github.com/johndoe

SUMMARY
Final-year computer science student interested in backend development.

EDUCATION
B.Tech in Computer Science, XYZ Institute of Technology | 2021 - 2025
CGPA: 8.4
Class XII, ABC Junior College | 2019 - 2021

SKILLS
Languages: Python, Java, SQL
Tools: Git, Docker, FastAPI (REST APIs, Pydantic)

EXPERIENCE
Python Developer Intern | Acme Tech | Jun 2024 - Aug 2024
- Built REST endpoints for an internal tool using FastAPI.
- Reduced report generation time by 30% by caching database queries.

PROJECTS
Student Attendance Tracker | Python, Flask
- Created a web app that tracks attendance for 120 students.

CERTIFICATIONS
- Python for Everybody (Coursera)
- AWS Cloud Practitioner Essentials

ACHIEVEMENTS
- Finalist in college hackathon 2024
"""


def make_docx_bytes(text: str) -> bytes:
    from docx import Document

    doc = Document()
    for line in text.split("\n"):
        if line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")  # real Word bullet
        else:
            doc.add_paragraph(line)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def make_pdf_bytes(text: str) -> bytes:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for line in text.split("\n"):
        pdf.multi_cell(0, 6, line or " ", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())