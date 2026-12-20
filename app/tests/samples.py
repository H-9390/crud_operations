"""Realistic sample resume text plus helpers that build PDF / DOCX bytes from it."""
import io

import pymupdf as fitz
from docx import Document

RAHUL_RESUME = """Rahul Sharma
Senior Software Engineer
Email: rahul.sharma@example.com | Phone: +91 98765 43210
Hyderabad, Telangana

SUMMARY
Full-stack engineer with 8 years of experience building enterprise web applications.

TECHNICAL SKILLS
C#, .NET Core, ASP.NET, Angular, TypeScript, SQL Server, Azure, Docker, Git, REST APIs

WORK EXPERIENCE
Senior Software Engineer, Infosys Ltd | Jan 2020 - Present
- Built microservices in C# and .NET Core for a banking client.
- Developed Angular dashboards used by 5,000 users.

Software Engineer, Tech Mahindra | Jun 2016 - Dec 2019
- Maintained SQL Server databases and REST APIs.

EDUCATION
B.Tech in Computer Science, JNTU Hyderabad, 2012 - 2016

CERTIFICATIONS
Microsoft Certified: Azure Developer Associate
AWS Certified Solutions Architect
"""

PRIYA_RESUME = """PRIYA NAIR
Data Scientist
priya.nair@mail.com
(+44) 7911 123456
Location: London, United Kingdom

EXPERIENCE
Data Scientist - Barclays Technologies (Mar 2021 - Present)
Built NLP models with Python, spaCy and PyTorch.
Junior Analyst at Accenture Solutions (2018 - 2021)

EDUCATION
Master of Science in Data Science
University of Edinburgh, 2018
"""


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(40, 40, 560, 800), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx(text: str) -> bytes:
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_blank_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


def make_encrypted_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "secret")
    data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="pw")
    doc.close()
    return data
