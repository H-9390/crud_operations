"""Turns PDF and DOCX bytes into plain text."""
import io
import logging
import re

import pymupdf as fitz  # PyMuPDF
from docx import Document

from app.utils.errors import EmptyDocumentError, InvalidFileError, PasswordProtectedError

logger = logging.getLogger(__name__)


def extract_text_from_pdf(content: bytes) -> str:
    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise InvalidFileError("The PDF file is corrupted or unreadable.") from exc
    try:
        if doc.needs_pass:
            raise PasswordProtectedError("Password-protected files are not supported.")
        return "\n".join(page.get_text() for page in doc)
    except PasswordProtectedError:
        raise
    except Exception as exc:
        raise InvalidFileError("The PDF file is corrupted or unreadable.") from exc
    finally:
        doc.close()


def extract_text_from_docx(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
    except Exception as exc:
        raise InvalidFileError("The DOCX file is corrupted or unreadable.") from exc
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:  # many resumes put content in tables
        for row in table.rows:
            lines.extend(cell.text for cell in row.cells)
    return "\n".join(lines)


def extract_text(content: bytes, extension: str) -> str:
    """Extract and clean text. Raises EmptyDocumentError for scanned or blank files."""
    if extension == ".pdf":
        text = extract_text_from_pdf(content)
    elif extension == ".docx":
        text = extract_text_from_docx(content)
    else:
        raise InvalidFileError(f"Unsupported extension: {extension}")
    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise EmptyDocumentError(
            "No text could be extracted. The file may be empty or a scanned image."
        )
    logger.info("Extracted %d characters of text", len(text))
    return text
