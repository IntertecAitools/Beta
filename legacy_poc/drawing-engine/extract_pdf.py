"""Extract selectable PDF text and OCR image-only pages when Tesseract is available.
OCR output is evidence for engineer review, never an approved take-off.
"""
from __future__ import annotations
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

EXTRACTOR_VERSION = "pdf-text-ocr-1.1.0"


def _ocr_page(page: Any) -> tuple[str, float | None, str | None]:
    """Return OCR text, mean confidence and a warning (if OCR is unavailable)."""
    try:
        import fitz
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        return "", None, f"OCR Python dependency unavailable: {exc}"

    command = os.environ.get("TESSERACT_CMD")
    if command:
        if not Path(command).is_file():
            return "", None, f"Configured Tesseract executable does not exist: {command}"
        pytesseract.pytesseract.tesseract_cmd = command
    elif not shutil.which("tesseract"):
        return "", None, "Tesseract executable not found; install Tesseract and set TESSERACT_CMD."

    pix = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
    image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    words = [word.strip() for word in data.get("text", []) if word and word.strip()]
    confidences = []
    for value, word in zip(data.get("conf", []), data.get("text", [])):
        try:
            confidence = float(value)
            if confidence >= 0 and word and word.strip():
                confidences.append(confidence)
        except (TypeError, ValueError):
            pass
    return " ".join(words), (round(sum(confidences) / len(confidences), 2) if confidences else None), None


def extract(path: Path, enable_ocr: bool = True) -> dict[str, Any]:
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("Install PyMuPDF: pip install pymupdf") from exc

    doc = fitz.open(path)
    pages = []
    warnings: list[str] = []
    ocr_pages = 0
    for index, page in enumerate(doc):
        text = page.get_text("text").strip()
        source = "SELECTABLE_TEXT" if text else "NO_TEXT"
        confidence = None
        warning = None
        if not text and enable_ocr:
            text, confidence, warning = _ocr_page(page)
            if text:
                source = "OCR"
                ocr_pages += 1
            elif warning:
                source = "OCR_UNAVAILABLE"
                warnings.append(f"Page {index + 1}: {warning}")
            else:
                source = "OCR_NO_TEXT_FOUND"
        pages.append({
            "page": index + 1,
            "width": round(page.rect.width, 2),
            "height": round(page.rect.height, 2),
            "text": text,
            "text_source": source,
            "ocr_confidence_avg": confidence,
        })

    return {
        "extractor_version": EXTRACTOR_VERSION,
        "file": path.name,
        "page_count": len(pages),
        "total_characters": sum(len(page["text"]) for page in pages),
        "ocr_pages": ocr_pages,
        "ocr_enabled": enable_ocr,
        "warnings": warnings,
        "pages": pages,
        "classification_status": "NOT_CLASSIFIED",
        "review_note": "Selectable text and OCR text are evidence only. OCR confidence is not a device count; drawing geometry, symbol recognition and quantity take-off require engineer review.",
    }


if __name__ == "__main__":
    try:
        enable_ocr = os.environ.get("BETA_PDF_OCR", "1").strip().lower() not in {"0", "false", "no"}
        print(json.dumps(extract(Path(sys.argv[1]), enable_ocr=enable_ocr), ensure_ascii=False))
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
