"""Checks on an uploaded file before we trust it."""
import hashlib
from pathlib import Path

from app.utils.errors import (
    FileTooLargeError,
    InvalidFileError,
    PasswordProtectedError,
    UnsupportedFileTypeError,
)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0"
PDF_SIGNATURE = b"%PDF"
DOCX_SIGNATURE = b"PK\x03\x04"  # DOCX is a ZIP archive


def validate_upload(filename: str, content: bytes, max_bytes: int) -> str:
    """Validate extension, size and real file type. Returns the extension (".pdf"/".docx")."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileTypeError("Only PDF and DOCX files are accepted.")
    if len(content) == 0:
        raise InvalidFileError("The uploaded file is empty.")
    if len(content) > max_bytes:
        raise FileTooLargeError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.")
    # The extension can be faked, so check the first bytes too.
    if ext == ".docx" and content.startswith(OLE_SIGNATURE):
        # Password-protected DOCX files are wrapped in an old-style OLE container.
        raise PasswordProtectedError("Password-protected files are not supported.")
    expected = PDF_SIGNATURE if ext == ".pdf" else DOCX_SIGNATURE
    if not content.startswith(expected):
        raise InvalidFileError("File content does not match its extension.")
    return ext


def sha256_of(content: bytes) -> str:
    """Fingerprint used to detect duplicate uploads."""
    return hashlib.sha256(content).hexdigest()
