from io import BytesIO
import sys
import unittest
from pathlib import Path

import fitz
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402


def _make_sample_png_bytes(lines: list[str]) -> bytes:
    img = Image.new("RGB", (760, 260), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 35
    for line in lines:
        draw.text((35, y), line, fill=(15, 23, 42))
        y += 45
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_digital_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=400)
    page.insert_text((50, 72), text, fontsize=16)
    data = doc.tobytes()
    doc.close()
    return data


def _make_scanned_pdf_bytes(lines: list[str]) -> bytes:
    png_bytes = _make_sample_png_bytes(lines)
    doc = fitz.open()
    page = doc.new_page(width=800, height=320)
    page.insert_image(fitz.Rect(20, 20, 780, 280), stream=png_bytes)
    data = doc.tobytes()
    doc.close()
    return data


class SmartDocPortalApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._client_cm = TestClient(app)
        cls.client = cls._client_cm.__enter__()
        cls.created_ids: list[str] = []

    @classmethod
    def tearDownClass(cls) -> None:
        for doc_id in cls.created_ids:
            try:
                cls.client.delete(f"/api/documents/{doc_id}")
            except Exception:
                pass
        cls._client_cm.__exit__(None, None, None)

    def test_01_health_endpoint(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertTrue(body["database_connected"])

    def test_02_upload_validation_rejects_invalid_files(self) -> None:
        # Unsupported extension
        res_ext = self.client.post(
            "/api/documents/upload",
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        )
        self.assertEqual(res_ext.status_code, 415)

        # Empty file
        res_empty = self.client.post(
            "/api/documents/upload",
            files={"file": ("empty.png", b"", "image/png")},
        )
        self.assertEqual(res_empty.status_code, 400)

        # Spoofed extension / bad magic bytes
        res_spoof = self.client.post(
            "/api/documents/upload",
            files={"file": ("fake.jpg", b"not really a jpeg", "image/jpeg")},
        )
        self.assertEqual(res_spoof.status_code, 400)

    def test_03_upload_png_ocr_search_update_and_preview(self) -> None:
        png_bytes = _make_sample_png_bytes([
            "INVOICE #2026-991",
            "Customer: SmartDoc Test",
            "Total Amount: USD 450",
        ])
        res = self.client.post(
            "/api/documents/upload",
            files={"file": ("invoice_test.png", png_bytes, "image/png")},
            data={"tags": "invoice, test-run"},
        )
        self.assertEqual(res.status_code, 201)
        doc = res.json()
        doc_id = doc["id"]
        self.created_ids.append(doc_id)

        self.assertEqual(doc["file_type"], "png")
        self.assertEqual(doc["processing_status"], "processed")
        self.assertIn("invoice", doc["tags"])
        self.assertGreater(doc["word_count"], 0)
        self.assertIn("2026", doc["extracted_text"])

        # Search by extracted text
        search_res = self.client.get("/api/documents/search", params={"q": "SmartDoc"})
        self.assertEqual(search_res.status_code, 200)
        ids = [item["id"] for item in search_res.json()["items"]]
        self.assertIn(doc_id, ids)

        # Preview file endpoint
        file_res = self.client.get(f"/api/documents/{doc_id}/file")
        self.assertEqual(file_res.status_code, 200)
        self.assertTrue(file_res.content.startswith(b"\x89PNG"))

        # Update tags via PATCH
        patch_res = self.client.patch(
            f"/api/documents/{doc_id}",
            json={"tags": ["invoice", "verified"]},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["tags"], ["invoice", "verified"])

    def test_04_upload_digital_and_scanned_pdfs(self) -> None:
        digital_pdf = _make_digital_pdf_bytes("Quarterly Architecture Report 2026 Alpha")
        res1 = self.client.post(
            "/api/documents/upload",
            files={"file": ("digital_report.pdf", digital_pdf, "application/pdf")},
            data={"tags": "report"},
        )
        self.assertEqual(res1.status_code, 201)
        doc1 = res1.json()
        self.created_ids.append(doc1["id"])
        self.assertEqual(doc1["processing_status"], "processed")
        self.assertEqual(doc1["ocr_method"], "pymupdf_text")
        self.assertIn("Quarterly Architecture Report", doc1["extracted_text"])

        preview_res = self.client.get(f"/api/documents/{doc1['id']}/preview", params={"page": 1})
        self.assertEqual(preview_res.status_code, 200)
        self.assertEqual(preview_res.headers["content-type"], "image/png")
        self.assertTrue(preview_res.content.startswith(b"\x89PNG"))

        scanned_pdf = _make_scanned_pdf_bytes(["SCANNED RECEIPT 8842", "Status: Approved"])
        res2 = self.client.post(
            "/api/documents/upload",
            files={"file": ("scanned_receipt.pdf", scanned_pdf, "application/pdf")},
            data={"tags": "receipt"},
        )
        self.assertEqual(res2.status_code, 201)
        doc2 = res2.json()
        self.created_ids.append(doc2["id"])
        self.assertEqual(doc2["processing_status"], "processed")
        self.assertTrue(doc2["ocr_method"].startswith("pymupdf_render+"))
        self.assertGreater(doc2["word_count"], 0)

    def test_05_corrupted_image_fails_gracefully_and_supports_retry(self) -> None:
        # Valid JPEG SOI bytes followed by corrupt garbage
        corrupt_jpg = b"\xff\xd8\xff\xe0" + b"corrupted-payload-bytes" * 10
        res = self.client.post(
            "/api/documents/upload",
            files={"file": ("broken_scan.jpg", corrupt_jpg, "image/jpeg")},
        )
        self.assertEqual(res.status_code, 201)
        doc = res.json()
        doc_id = doc["id"]
        self.created_ids.append(doc_id)

        self.assertEqual(doc["processing_status"], "failed")
        self.assertTrue(doc["error_message"])

        retry_res = self.client.post(f"/api/documents/{doc_id}/retry")
        self.assertEqual(retry_res.status_code, 200)
        self.assertEqual(retry_res.json()["processing_status"], "failed")

    def test_06_stats_chart_and_delete(self) -> None:
        stats_res = self.client.get("/api/documents/stats")
        self.assertEqual(stats_res.status_code, 200)
        stats = stats_res.json()
        self.assertGreaterEqual(stats["total_documents"], 1)
        self.assertIn("by_file_type", stats)

        chart_res = self.client.get("/api/documents/stats/chart")
        self.assertEqual(chart_res.status_code, 200)
        self.assertEqual(chart_res.headers["content-type"], "image/png")
        self.assertTrue(chart_res.content.startswith(b"\x89PNG"))

        # Delete first created document and confirm 404 afterward
        if self.created_ids:
            target_id = self.created_ids.pop(0)
            del_res = self.client.delete(f"/api/documents/{target_id}")
            self.assertEqual(del_res.status_code, 200)
            self.assertTrue(del_res.json()["deleted"])

            missing_res = self.client.get(f"/api/documents/{target_id}")
            self.assertEqual(missing_res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
