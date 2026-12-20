import pytest

from app.services.text_extractor import extract_text
from app.tests.samples import (
    RAHUL_RESUME, make_blank_pdf, make_docx, make_encrypted_pdf, make_pdf,
)
from app.utils.errors import EmptyDocumentError, InvalidFileError, PasswordProtectedError


def test_pdf_extraction():
    text = extract_text(make_pdf(RAHUL_RESUME), ".pdf")
    assert "Rahul Sharma" in text
    assert "rahul.sharma@example.com" in text


def test_docx_extraction():
    text = extract_text(make_docx(RAHUL_RESUME), ".docx")
    assert "Infosys Ltd" in text


def test_blank_pdf_is_rejected():
    with pytest.raises(EmptyDocumentError):
        extract_text(make_blank_pdf(), ".pdf")


def test_password_protected_pdf_is_rejected():
    with pytest.raises(PasswordProtectedError):
        extract_text(make_encrypted_pdf(), ".pdf")


def test_corrupted_files_are_rejected():
    with pytest.raises(InvalidFileError):
        extract_text(b"%PDF-1.4 this is not really a pdf", ".pdf")
    with pytest.raises(InvalidFileError):
        extract_text(b"PK\x03\x04 broken", ".docx")
