import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz
from PIL import Image, ImageDraw, ImageFont

from extract_pdf import extract


class PdfOcrTests(unittest.TestCase):
    def test_selectable_text_is_preserved_without_ocr(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "digital.pdf"
            doc = fitz.open()
            page = doc.new_page()
            page.insert_text((72, 72), "BETA DIGITAL DRAWING")
            doc.save(path)
            doc.close()
            result = extract(path, enable_ocr=False)
            self.assertIn("BETA DIGITAL DRAWING", result["pages"][0]["text"])
            self.assertEqual(result["pages"][0]["text_source"], "SELECTABLE_TEXT")
            self.assertEqual(result["ocr_pages"], 0)

    def test_image_only_page_is_ocr_processed_when_available(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            image_path = folder / "page.png"
            pdf_path = folder / "scan.pdf"
            image = Image.new("RGB", (1400, 500), "white")
            draw = ImageDraw.Draw(image)
            draw.text((80, 140), "BETA DRAWING REVISION A", fill="black")
            image.save(image_path)
            doc = fitz.open()
            page = doc.new_page(width=700, height=250)
            page.insert_image(page.rect, filename=str(image_path))
            doc.save(pdf_path)
            doc.close()
            result = extract(pdf_path, enable_ocr=True)
            # In environments without the Tesseract binary this is a documented warning, not a false pass.
            if result["pages"][0]["text_source"] == "OCR":
                self.assertIn("BETA", result["pages"][0]["text"].upper())
                self.assertEqual(result["ocr_pages"], 1)
            else:
                self.assertTrue(result["warnings"])

    def test_missing_configured_tesseract_returns_warning_not_crash(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            image_path = folder / "page.png"
            pdf_path = folder / "scan.pdf"
            image = Image.new("RGB", (600, 200), "white")
            ImageDraw.Draw(image).text((30, 60), "SCAN", fill="black")
            image.save(image_path)
            doc = fitz.open(); page = doc.new_page(width=300, height=100); page.insert_image(page.rect, filename=str(image_path)); doc.save(pdf_path); doc.close()
            previous = os.environ.get("TESSERACT_CMD")
            os.environ["TESSERACT_CMD"] = str(folder / "missing-tesseract.exe")
            try:
                result = extract(pdf_path, enable_ocr=True)
                self.assertEqual(result["pages"][0]["text_source"], "OCR_UNAVAILABLE")
                self.assertTrue(result["warnings"])
            finally:
                if previous is None: os.environ.pop("TESSERACT_CMD", None)
                else: os.environ["TESSERACT_CMD"] = previous


if __name__ == "__main__":
    unittest.main()
