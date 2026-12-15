from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
import shutil
import threading
from typing import Optional

import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
import pytesseract
from rapidocr_onnxruntime import RapidOCR

from app.models.document import FileType, ProcessingStatus

MAX_SCANNED_PDF_PAGES = 10

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "all", "can", "will",
    "into", "its", "out", "use", "using", "used", "also", "such", "than",
    "then", "them", "they", "their", "there", "these", "those", "which",
    "what", "when", "where", "who", "how", "more", "most", "some", "any",
    "each", "other", "about", "been", "being", "over", "under", "between",
    "page", "file", "document", "date", "total", "per", "may", "only",
}

_ocr_lock = threading.Lock()
_rapidocr_instance: Optional[RapidOCR] = None


def _get_rapidocr() -> RapidOCR:
    global _rapidocr_instance
    if _rapidocr_instance is None:
        with _ocr_lock:
            if _rapidocr_instance is None:
                _rapidocr_instance = RapidOCR()
    return _rapidocr_instance


@dataclass
class ExtractionResult:
    """Structured output from image OCR or PDF text extraction."""

    status: ProcessingStatus
    extracted_text: str
    ocr_method: str
    ocr_note: Optional[str]
    page_count: int
    error_message: Optional[str]
    word_count: int
    character_count: int
    summary_keywords: list[str]
    summary_text: str


def build_text_insights(text: str) -> tuple[int, int, list[str], str]:
    """Compute word count, character count, top keywords, and a concise summary."""
    cleaned = text.strip()
    if not cleaned:
        return 0, 0, [], ""

    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]*", cleaned)
    word_count = len(words)
    character_count = len(cleaned)

    filtered = [
        w.lower()
        for w in words
        if len(w) >= 3 and not w.isdigit() and w.lower() not in STOPWORDS
    ]
    counts = Counter(filtered)
    keywords = [term for term, _ in counts.most_common(8)]

    lines = [
        line.strip()
        for line in cleaned.splitlines()
        if line.strip() and not line.strip().startswith("--- Page ")
    ]
    summary_parts: list[str] = []
    char_budget = 0
    for line in lines:
        if len(line) < 4:
            continue
        summary_parts.append(line)
        char_budget += len(line)
        if len(summary_parts) >= 3 or char_budget >= 240:
            break

    summary_text = " ".join(summary_parts)
    if len(summary_text) > 280:
        summary_text = summary_text[:277].rstrip() + "..."

    return word_count, character_count, keywords, summary_text


def _has_tesseract(tesseract_cmd: Optional[str]) -> Optional[str]:
    if tesseract_cmd:
        path = Path(tesseract_cmd)
        if path.exists():
            return str(path)
    return shutil.which("tesseract")


def _run_image_ocr(
    image: Image.Image,
    ocr_engine: str,
    tesseract_cmd: Optional[str],
) -> tuple[str, str]:
    normalized = ImageOps.exif_transpose(image).convert("RGB")
    engine = (ocr_engine or "auto").lower()

    if engine == "tesseract":
        cmd = _has_tesseract(tesseract_cmd)
        if not cmd:
            raise RuntimeError(
                "Tesseract binary not found on PATH. Install Tesseract OCR or set OCR_ENGINE=auto."
            )
        pytesseract.pytesseract.tesseract_cmd = cmd
        text = pytesseract.image_to_string(normalized).strip()
        return text, "pytesseract"

    try:
        ocr = _get_rapidocr()
        arr = np.array(normalized)
        result, _ = ocr(arr)
        lines = [item[1].strip() for item in (result or []) if len(item) >= 2 and item[1].strip()]
        return "\n".join(lines).strip(), "rapidocr-onnxruntime"
    except Exception as rapid_err:
        if engine == "auto":
            cmd = _has_tesseract(tesseract_cmd)
            if cmd:
                pytesseract.pytesseract.tesseract_cmd = cmd
                text = pytesseract.image_to_string(normalized).strip()
                return text, "pytesseract"
        raise rapid_err


def _process_image(
    file_path: Path,
    ocr_engine: str,
    tesseract_cmd: Optional[str],
) -> ExtractionResult:
    try:
        with Image.open(file_path) as img:
            img.load()
            text, method = _run_image_ocr(img, ocr_engine, tesseract_cmd)
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        return ExtractionResult(
            status=ProcessingStatus.FAILED,
            extracted_text="",
            ocr_method=ocr_engine or "auto",
            ocr_note=None,
            page_count=1,
            error_message=f"Image is corrupted or unreadable: {exc}",
            word_count=0,
            character_count=0,
            summary_keywords=[],
            summary_text="",
        )
    except Exception as exc:
        return ExtractionResult(
            status=ProcessingStatus.FAILED,
            extracted_text="",
            ocr_method=ocr_engine or "auto",
            ocr_note=None,
            page_count=1,
            error_message=f"OCR processing failed: {exc}",
            word_count=0,
            character_count=0,
            summary_keywords=[],
            summary_text="",
        )

    word_count, char_count, keywords, summary = build_text_insights(text)
    note = None if text else "Image processed successfully, but no readable text was detected."
    return ExtractionResult(
        status=ProcessingStatus.PROCESSED,
        extracted_text=text,
        ocr_method=method,
        ocr_note=note,
        page_count=1,
        error_message=None,
        word_count=word_count,
        character_count=char_count,
        summary_keywords=keywords,
        summary_text=summary,
    )


def _process_pdf(
    file_path: Path,
    ocr_engine: str,
    enable_scanned_pdf_ocr: bool,
    tesseract_cmd: Optional[str],
) -> ExtractionResult:
    try:
        doc = fitz.open(file_path)
    except Exception as exc:
        return ExtractionResult(
            status=ProcessingStatus.FAILED,
            extracted_text="",
            ocr_method="pymupdf",
            ocr_note=None,
            page_count=0,
            error_message=f"PDF file is corrupted or unreadable: {exc}",
            word_count=0,
            character_count=0,
            summary_keywords=[],
            summary_text="",
        )

    try:
        if doc.is_encrypted and not doc.authenticate(""):
            return ExtractionResult(
                status=ProcessingStatus.FAILED,
                extracted_text="",
                ocr_method="pymupdf",
                ocr_note=None,
                page_count=doc.page_count,
                error_message="PDF is password-protected or encrypted and cannot be read.",
                word_count=0,
                character_count=0,
                summary_keywords=[],
                summary_text="",
            )

        page_count = doc.page_count
        if page_count == 0:
            return ExtractionResult(
                status=ProcessingStatus.FAILED,
                extracted_text="",
                ocr_method="pymupdf",
                ocr_note=None,
                page_count=0,
                error_message="PDF contains zero pages.",
                word_count=0,
                character_count=0,
                summary_keywords=[],
                summary_text="",
            )

        page_texts: list[str] = []
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            if text:
                prefix = f"--- Page {idx} ---\n" if page_count > 1 else ""
                page_texts.append(f"{prefix}{text}")

        if page_texts:
            combined = "\n\n".join(page_texts).strip()
            word_count, char_count, keywords, summary = build_text_insights(combined)
            return ExtractionResult(
                status=ProcessingStatus.PROCESSED,
                extracted_text=combined,
                ocr_method="pymupdf_text",
                ocr_note=f"Extracted embedded text from {page_count} page(s).",
                page_count=page_count,
                error_message=None,
                word_count=word_count,
                character_count=char_count,
                summary_keywords=keywords,
                summary_text=summary,
            )

        if not enable_scanned_pdf_ocr:
            return ExtractionResult(
                status=ProcessingStatus.PROCESSED,
                extracted_text="",
                ocr_method="pymupdf_text_only",
                ocr_note=(
                    "No selectable text found in PDF. Scanned-PDF OCR is currently disabled."
                ),
                page_count=page_count,
                error_message=None,
                word_count=0,
                character_count=0,
                summary_keywords=[],
                summary_text="",
            )

        # Fallback to rendering scanned PDF pages and running image OCR
        ocr_pages: list[str] = []
        used_method = "pymupdf_render+rapidocr"
        pages_to_scan = min(page_count, MAX_SCANNED_PDF_PAGES)
        for idx in range(pages_to_scan):
            page = doc.load_page(idx)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            with Image.open(BytesIO(pix.tobytes("png"))) as page_img:
                page_text, engine_name = _run_image_ocr(page_img, ocr_engine, tesseract_cmd)
                used_method = f"pymupdf_render+{engine_name}"
            if page_text:
                prefix = f"--- Page {idx + 1} ---\n" if page_count > 1 else ""
                ocr_pages.append(f"{prefix}{page_text}")

        combined_ocr = "\n\n".join(ocr_pages).strip()
        word_count, char_count, keywords, summary = build_text_insights(combined_ocr)

        if page_count > MAX_SCANNED_PDF_PAGES:
            note = (
                f"Scanned PDF detected; OCR applied to first {MAX_SCANNED_PDF_PAGES} "
                f"of {page_count} pages."
            )
        elif combined_ocr:
            note = f"Scanned PDF detected; extracted text from {pages_to_scan} page(s) via OCR."
        else:
            note = "Scanned PDF processed via OCR, but no readable text was detected."

        return ExtractionResult(
            status=ProcessingStatus.PROCESSED,
            extracted_text=combined_ocr,
            ocr_method=used_method,
            ocr_note=note,
            page_count=page_count,
            error_message=None,
            word_count=word_count,
            character_count=char_count,
            summary_keywords=keywords,
            summary_text=summary,
        )
    except Exception as exc:
        return ExtractionResult(
            status=ProcessingStatus.FAILED,
            extracted_text="",
            ocr_method="pymupdf",
            ocr_note=None,
            page_count=doc.page_count if hasattr(doc, "page_count") else 0,
            error_message=f"PDF extraction failed: {exc}",
            word_count=0,
            character_count=0,
            summary_keywords=[],
            summary_text="",
        )
    finally:
        doc.close()


def extract_document_text(
    file_path: Path,
    file_type: FileType,
    ocr_engine: str = "auto",
    enable_scanned_pdf_ocr: bool = True,
    tesseract_cmd: Optional[str] = None,
) -> ExtractionResult:
    """Run image OCR or PDF text extraction synchronously (call via threadpool in async routes)."""
    if file_type == FileType.PDF:
        return _process_pdf(file_path, ocr_engine, enable_scanned_pdf_ocr, tesseract_cmd)
    return _process_image(file_path, ocr_engine, tesseract_cmd)


def render_pdf_page_png(file_path: Path, page_num: int = 1) -> bytes:
    """Render a single PDF page to PNG bytes for cross-device mobile/desktop preview."""
    doc = fitz.open(file_path)
    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise ValueError("PDF is password-protected or encrypted.")
        if doc.page_count == 0:
            raise ValueError("PDF contains zero pages.")
        safe_page = max(1, min(page_num, doc.page_count))
        page = doc.load_page(safe_page - 1)
        pix = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()
