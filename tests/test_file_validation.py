import io
import zipfile

import pytest

from app.core.file_validation import FileValidationError, validate_upload
from tests.helpers import SAMPLE_RESUME_TEXT, make_docx_bytes, make_pdf_bytes

ALLOWED = {"pdf", "docx"}
MAX_BYTES = 5 * 1024 * 1024


def _status(filename, content):
    with pytest.raises(FileValidationError) as exc:
        validate_upload(filename, content, ALLOWED, MAX_BYTES)
    return exc.value.status_code


def test_accepts_real_pdf():
    pdf = make_pdf_bytes(SAMPLE_RESUME_TEXT)
    assert validate_upload("cv.pdf", pdf, ALLOWED, MAX_BYTES) == "pdf"


def test_accepts_real_docx():
    docx = make_docx_bytes(SAMPLE_RESUME_TEXT)
    assert validate_upload("cv.DOCX", docx, ALLOWED, MAX_BYTES) == "docx"


def test_rejects_wrong_extension():
    assert _status("cv.exe", b"MZ-not-a-resume") == 415


def test_rejects_fake_pdf():
    assert _status("cv.pdf", b"just some text renamed to pdf") == 415


def test_rejects_empty_file():
    assert _status("cv.pdf", b"") == 400


def test_rejects_oversize_file():
    assert _status("cv.pdf", b"%PDF-" + b"0" * (MAX_BYTES + 1)) == 413


def test_rejects_docx_that_is_not_a_zip():
    assert _status("cv.docx", b"definitely not a zip file") == 415


def test_rejects_zip_without_word_document():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("hello.txt", "hi")
    assert _status("cv.docx", buffer.getvalue()) == 415