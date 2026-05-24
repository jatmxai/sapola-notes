#!/usr/bin/env python
"""
Convert a PDF to DOCX with editable text and non-text content as images.

This tool uses PyMuPDF to read PDF page blocks and python-docx to write a
Word document. Text blocks are inserted as editable Word text. Image blocks
are inserted as images. If a page has no extractable text, the page is added
as a full-page image because it is probably scanned or image-only.
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import tempfile
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Inches, Pt
from PIL import Image


PAGE_WIDTH_INCHES = 6.5
IMAGE_MAX_WIDTH_INCHES = 5.9
INVALID_XML_CHARS = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert PDF to DOCX: editable text, images for diagrams/non-text blocks."
    )
    parser.add_argument("input_pdf", help="Path to input PDF")
    parser.add_argument(
        "output_docx",
        nargs="?",
        help="Path to output DOCX. Defaults to the PDF name with .docx",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace output DOCX if it already exists",
    )
    parser.add_argument(
        "--no-page-headings",
        action="store_true",
        help="Do not add Page N headings before each page",
    )
    parser.add_argument(
        "--render-empty-pages-dpi",
        type=int,
        default=180,
        help="DPI for image-only pages. Default: 180",
    )
    parser.add_argument(
        "--pages",
        help="Optional page selection, e.g. 1-3,8,10-12. Uses PDF page numbers starting at 1.",
    )
    return parser.parse_args()


def ensure_paths(input_pdf: str, output_docx: str | None, overwrite: bool) -> tuple[Path, Path]:
    pdf_path = Path(input_pdf).expanduser().resolve()
    if not pdf_path.exists():
        raise FileNotFoundError(f"Input PDF not found: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Input must be a PDF: {pdf_path}")

    docx_path = Path(output_docx).expanduser().resolve() if output_docx else pdf_path.with_suffix(".docx")
    if docx_path.suffix.lower() != ".docx":
        raise ValueError(f"Output must end with .docx: {docx_path}")
    if docx_path.exists() and not overwrite:
        raise FileExistsError(f"Output already exists. Use --overwrite: {docx_path}")

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    return pdf_path, docx_path


def configure_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.55)
    section.right_margin = Inches(0.55)

    styles = document.styles
    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(10.5)
    styles["Heading 1"].font.name = "Arial"
    styles["Heading 1"].font.size = Pt(14)


def clean_text(text: str) -> str:
    text = INVALID_XML_CHARS.sub("", text)
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return " ".join(lines)


def add_text_block(document: Document, text: str) -> None:
    text = clean_text(text)
    if not text:
        return

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.add_run(text)


def image_bytes_to_png(image_bytes: bytes) -> bytes | None:
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGB")
            output = io.BytesIO()
            image.save(output, format="PNG")
            return output.getvalue()
    except Exception:
        return None


def add_image_bytes(document: Document, image_bytes: bytes, max_width: float = IMAGE_MAX_WIDTH_INCHES) -> bool:
    png_bytes = image_bytes_to_png(image_bytes)
    if not png_bytes:
        return False

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(png_bytes)
        tmp_path = Path(tmp.name)

    try:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(5)
        run = paragraph.add_run()
        run.add_picture(str(tmp_path), width=Inches(max_width))
        return True
    finally:
        try:
            tmp_path.unlink()
        except OSError:
            pass


def render_page_to_png(page: fitz.Page, dpi: int) -> bytes:
    pixmap = page.get_pixmap(dpi=dpi, alpha=False)
    return pixmap.tobytes("png")


def add_page_heading(document: Document, page_number: int) -> None:
    heading = document.add_paragraph()
    heading.style = document.styles["Heading 1"]
    heading.paragraph_format.space_before = Pt(3)
    heading.paragraph_format.space_after = Pt(6)
    heading.add_run(f"Page {page_number}")


def add_page_break(document: Document) -> None:
    paragraph = document.add_paragraph()
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def parse_page_selection(selection: str | None, total_pages: int) -> list[int]:
    if not selection:
        return list(range(total_pages))

    pages: set[int] = set()
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            start = int(start_text)
            end = int(end_text)
            if start > end:
                raise ValueError(f"Invalid descending page range: {part}")
            pages.update(range(start, end + 1))
        else:
            pages.add(int(part))

    invalid = [page for page in pages if page < 1 or page > total_pages]
    if invalid:
        raise ValueError(f"Page selection out of range. PDF has {total_pages} pages; invalid: {invalid}")

    return [page - 1 for page in sorted(pages)]


def convert_pdf_to_docx(
    pdf_path: Path,
    docx_path: Path,
    add_headings: bool,
    empty_page_dpi: int,
    page_selection: str | None,
) -> None:
    source = fitz.open(pdf_path)
    document = Document()
    configure_document(document)
    selected_pages = parse_page_selection(page_selection, source.page_count)

    for output_index, page_index in enumerate(selected_pages, start=1):
        page = source[page_index]
        page_number = page_index + 1
        if output_index > 1:
            add_page_break(document)
        if add_headings:
            add_page_heading(document, page_number)

        page_dict = page.get_text("dict")
        blocks = sorted(
            page_dict.get("blocks", []),
            key=lambda block: (round(block.get("bbox", [0, 0, 0, 0])[1], 1), round(block.get("bbox", [0, 0, 0, 0])[0], 1)),
        )

        text_blocks = 0
        inserted_anything = False

        for block in blocks:
            block_type = block.get("type")
            if block_type == 0:
                text = "\n".join(
                    span.get("text", "")
                    for line in block.get("lines", [])
                    for span in line.get("spans", [])
                )
                if clean_text(text):
                    add_text_block(document, text)
                    text_blocks += 1
                    inserted_anything = True
            elif block_type == 1 and block.get("image"):
                if add_image_bytes(document, block["image"]):
                    inserted_anything = True

        if not inserted_anything or text_blocks == 0:
            note = document.add_paragraph()
            note.paragraph_format.space_after = Pt(5)
            note.add_run("[Image-only/scanned page inserted as image. OCR is needed for editable text.]").italic = True
            add_image_bytes(document, render_page_to_png(page, empty_page_dpi), max_width=PAGE_WIDTH_INCHES)

    document.save(docx_path)
    source.close()


def main() -> int:
    args = parse_args()
    try:
        pdf_path, docx_path = ensure_paths(args.input_pdf, args.output_docx, args.overwrite)
        convert_pdf_to_docx(
            pdf_path=pdf_path,
            docx_path=docx_path,
            add_headings=not args.no_page_headings,
            empty_page_dpi=args.render_empty_pages_dpi,
            page_selection=args.pages,
        )
        print(f"Created: {docx_path}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
