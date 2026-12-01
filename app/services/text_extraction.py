"""Get raw text (and hyperlinks) out of PDF / DOCX files, entirely in memory."""

import io
from dataclasses import dataclass, field

import pdfplumber
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

MAX_PDF_PAGES = 10


class ExtractionError(Exception):
    pass


@dataclass
class ExtractedDocument:
    text: str
    links: list[str] = field(default_factory=list)
    pages: int | None = None


def extract_text(content: bytes, ext: str) -> ExtractedDocument:
    if ext == "pdf":
        return extract_pdf(content)
    if ext == "docx":
        return extract_docx(content)
    raise ExtractionError(f"Unsupported file type: {ext}")


def extract_pdf(content: bytes) -> ExtractedDocument:
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise ExtractionError(
                    f"PDF has more than {MAX_PDF_PAGES} pages. A resume should be shorter."
                )
            parts: list[str] = []
            links: list[str] = []
            for page in pdf.pages:
                parts.append(page.extract_text() or "")
                links.extend(h["uri"] for h in page.hyperlinks if h.get("uri"))
            return ExtractedDocument("\n".join(parts), links, len(pdf.pages))
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(
            "Could not read this PDF. It may be corrupted or password-protected."
        ) from exc


def _is_list_paragraph(p: Paragraph) -> bool:
    """Word stores bullets as formatting, not characters, so we detect them."""
    style_name = p.style.name if p.style is not None and p.style.name else ""
    ppr = p._p.pPr
    has_numbering = ppr is not None and ppr.numPr is not None
    return "list" in style_name.lower() or has_numbering


def _paragraph_line(p: Paragraph) -> str | None:
    text = p.text.strip()
    if not text:
        return None
    return ("• " + text) if _is_list_paragraph(p) else text


def extract_docx(content: bytes) -> ExtractedDocument:
    try:
        doc = Document(io.BytesIO(content))
        lines: list[str] = []

        # Contact details are often placed in the page header
        for p in doc.sections[0].header.paragraphs:
            if p.text.strip():
                lines.append(p.text.strip())

        # Walk the body in order so tables and paragraphs stay in sequence
        for child in doc.element.body.iterchildren():
            if child.tag == qn("w:p"):
                line = _paragraph_line(Paragraph(child, doc))
                if line:
                    lines.append(line)
            elif child.tag == qn("w:tbl"):
                seen_cells: list = []
                for row in Table(child, doc).rows:
                    for cell in row.cells:
                        if any(cell._tc is c for c in seen_cells):  # merged cells repeat
                            continue
                        seen_cells.append(cell._tc)
                        for p in cell.paragraphs:
                            line = _paragraph_line(p)
                            if line:
                                lines.append(line)

        links = [
            rel.target_ref
            for rel in doc.part.rels.values()
            if rel.is_external and rel.reltype.endswith("/hyperlink")
        ]
        return ExtractedDocument("\n".join(lines), links)
    except Exception as exc:
        raise ExtractionError("Could not read this DOCX file.") from exc