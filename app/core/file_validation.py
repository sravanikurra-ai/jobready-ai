"""Never trust an upload. Check size, extension AND real content."""

import io
import zipfile

MAX_UNZIPPED_BYTES = 50 * 1024 * 1024  # protects against zip bombs



class FileValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def validate_upload(
    filename: str | None,
    content: bytes,
    allowed_extensions: set[str],
    max_bytes: int,
) -> str:
    """Return the validated extension ('pdf' or 'docx') or raise FileValidationError."""
    if not filename:
        raise FileValidationError("A file name is required.")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in allowed_extensions:
        allowed = ", ".join(sorted(allowed_extensions)).upper()
        raise FileValidationError(f"Only these file types are accepted: {allowed}.", 415)

    if len(content) == 0:
        raise FileValidationError("The uploaded file is empty.", 400)
    if len(content) > max_bytes:
        raise FileValidationError(f"File is larger than {max_bytes // (1024 * 1024)} MB.", 413)

    if ext == "pdf" and not content.startswith(b"%PDF-"):
        raise FileValidationError("This file is not a real PDF.", 415)
    if ext == "docx":
        _check_docx(content)
    return ext


def _check_docx(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise FileValidationError("This file is not a real DOCX.", 415)
            if sum(i.file_size for i in zf.infolist()) > MAX_UNZIPPED_BYTES:
                raise FileValidationError("DOCX contents are too large.", 413)
    except zipfile.BadZipFile as exc:
        raise FileValidationError("This file is not a real DOCX.", 415) from exc

