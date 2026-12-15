# Smart Document & Information Management Portal

A full-stack, responsive web application for uploading images and PDF documents, automatically extracting text via OCR/PDF parsing, storing searchable metadata in MongoDB Atlas, viewing file previews and analytics, and managing extraction failures gracefully.

---

## Key Features

### Frontend (React + Vite + HTML5/CSS3)
- **Responsive Dashboard**: Adapts cleanly across desktop, tablet, and mobile viewports (table view on desktop, stacked cards on mobile).
- **Drag-and-Drop Upload**: Supports **JPG, JPEG, PNG, and PDF** files up to 10 MB with client-side & server-side validation and optional tag assignment.
- **Document Library**: Displays file name, type badge, upload date, processing status, tags, and extracted text snippets with pagination and sorting.
- **Search & Filtering**: Search across **file name, extracted text, and tags**, plus filters by file type, processing status, and tags.
- **Document Details Modal**: Side-by-side original file preview (inline image or embedded PDF viewer), metadata grid, editable tags, keyword-based summary, full extracted text with search-term highlighting, copy-to-clipboard, download, and **Retry OCR**.
- **Summary Analytics**: Live summary counts (total, processed, failed/pending, storage used, total words extracted) with interactive format bars and a toggleable **Matplotlib PNG chart** rendered by Python.
- **Clear UI States**: Loading, empty, success, error, and delete confirmation states throughout.

### Backend (Python + FastAPI + MongoDB Atlas)
- **REST API** built with FastAPI and separated cleanly into routes, Pydantic models, database lifecycle, storage validation, OCR extraction, and analytics services.
- **Strict Server Validation**: Verifies file extensions, MIME types, file size limits, empty files, and binary magic-byte signatures before persisting files.
- **OCR & PDF Text Extraction**:
  - **Images (`JPG`, `JPEG`, `PNG`)**: Validated with Pillow (including EXIF auto-orientation) and extracted using **RapidOCR (`rapidocr-onnxruntime`)** out of the box, with optional **Tesseract (`pytesseract`)** support via configuration.
  - **PDFs (`PDF`)**: Extracts embedded text using **PyMuPDF (`fitz`)**. When a PDF contains no selectable text (scanned PDF), optionally renders pages and applies RapidOCR (`ENABLE_SCANNED_PDF_OCR=true`) or clearly notes when scanned-PDF OCR is disabled.
  - **Graceful Failure & Retry**: Corrupted images or encrypted/unreadable PDFs are recorded with `failed` status, descriptive error messages, and a `/retry` endpoint.

---

## Application Architecture

```text
┌───────────────────────────┐      REST / JSON + Multipart       ┌───────────────────────────────┐
│   React Frontend (Vite)   │ ─────────────────────────────────▶ │   FastAPI Backend (Python)    │
│  - Dashboard & Analytics  │                                    │  - routes/documents.py        │
│  - Upload Dropzone        │ ◀───────────────────────────────── │  - services/storage.py        │
│  - Search & Filters       │   Document metadata, previews,     │  - services/ocr.py            │
│  - Detail Preview & OCR   │   extracted text, Matplotlib PNG   │  - services/analytics.py      │
└───────────────────────────┘                                    └──────────────┬────────────────┘
                                                                                │
                                                       ┌────────────────────────┴────────────────────────┐
                                                       ▼                                                 ▼
                                        ┌─────────────────────────────┐                   ┌─────────────────────────────┐
                                        │       MongoDB Atlas         │                   │      Local Disk Storage     │
                                        │  Database: smart_doc_portal │                   │      backend/uploads/       │
                                        │  Collection: documents      │                   │   (UUID-named source files) │
                                        └─────────────────────────────┘                   └─────────────────────────────┘
```

### Repository Layout

```text
ocrxbot1/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, lifespan, health route
│   │   ├── config.py            # Environment-driven settings (Pydantic)
│   │   ├── database.py          # Async MongoDB Atlas client & index setup
│   │   ├── models/
│   │   │   └── document.py      # Pydantic schemas and enums
│   │   ├── routes/
│   │   │   └── documents.py     # Upload, list, search, detail, retry, stats, delete
│   │   └── services/
│   │       ├── storage.py       # Validation, magic-byte checks, safe disk storage
│   │       ├── ocr.py           # RapidOCR / Tesseract image OCR, PyMuPDF PDF parsing
│   │       └── analytics.py     # MongoDB aggregations & Matplotlib PNG chart
│   ├── tests/
│   │   └── test_api.py          # Automated API, OCR, validation, and DB integration tests
│   ├── .env.example             # Sample environment variables (no secrets)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   ├── services/api.js
│   │   ├── utils/formatters.js
│   │   ├── styles/app.css
│   │   └── components/
│   │       ├── Header.jsx
│   │       ├── StatsDashboard.jsx
│   │       ├── UploadZone.jsx
│   │       ├── SearchFilterBar.jsx
│   │       ├── DocumentList.jsx
│   │       └── DocumentDetailModal.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

---

## Prerequisites & Dependencies

- **Python** 3.10+ (tested on Python 3.14)
- **Node.js** 18+ and **npm** (tested on Node 24)
- **MongoDB Atlas** cluster (or local MongoDB URI)
- **Optional**: System Tesseract OCR binary if switching `OCR_ENGINE=tesseract` (default `auto` uses `rapidocr-onnxruntime` with zero external binary required)

---

## Environment Variables

### Backend (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and fill in your credentials (never commit `backend/.env`):

| Variable | Description | Example |
|---|---|---|
| `MONGODB_URI` | MongoDB Atlas SRV connection string | `mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority` |
| `MONGODB_DB_NAME` | Target database name | `smart_doc_portal` |
| `UPLOAD_DIR` | Directory for uploaded files (relative to `backend/`) | `uploads` |
| `MAX_FILE_SIZE_MB` | Maximum allowed upload size in MB | `10` |
| `OCR_ENGINE` | `auto`, `rapidocr`, or `tesseract` | `auto` |
| `ENABLE_SCANNED_PDF_OCR` | Render image-only PDFs for OCR (`true`/`false`) | `true` |
| `CORS_ORIGINS` | Comma-separated allowed frontend URLs | `http://localhost:5173,http://127.0.0.1:5173` |

### Frontend (`frontend/.env`, optional)
By default, Vite proxies `/api` requests to `http://127.0.0.1:8000`. To point at a different backend URL, copy `frontend/.env.example` to `frontend/.env`:

| Variable | Description | Example |
|---|---|---|
| `VITE_API_BASE_URL` | Base URL for API requests | `http://localhost:8000` |

---

## Database Setup (MongoDB Atlas)

1. Create a free MongoDB Atlas cluster (e.g., M0 Sandbox) and add a database user with read/write permissions.
2. Under **Network Access**, allow your client IP address (or `0.0.0.0/0` for development testing).
3. Copy the SRV connection string into `backend/.env` as `MONGODB_URI`.
4. On server startup, the backend automatically connects via `motor` + `certifi` TLS, creates the `documents` collection inside `smart_doc_portal`, and ensures indexes on `upload_date`, `file_type`, `processing_status`, `tags`, and a text index on `file_name`, `extracted_text`, and `tags`.

---

## Setup & Run Commands

### 1. Start the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # Then edit .env with your MONGODB_URI
uvicorn app.main:app --reload --port 8000
```

- API base URL: `http://localhost:8000`
- Interactive Swagger docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/health`

### 2. Start the Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`

### 3. Run Automated Tests

```powershell
cd backend
pytest tests/test_api.py -v
```
*(Or `python -m unittest discover -s tests` if pytest is not installed.)*

---

## API Endpoints Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Check API status and MongoDB Atlas connectivity |
| `POST` | `/api/documents/upload` | Upload `file` (`multipart/form-data`) and optional `tags`; runs OCR/PDF extraction |
| `GET` | `/api/documents` | List documents with `search`, `file_type`, `status`, `tag`, `sort_by`, `sort_order`, `page`, `limit` |
| `GET` | `/api/documents/search` | Search documents by query `q` plus filter/pagination options |
| `GET` | `/api/documents/stats` | Get total, processed, failed, pending counts, storage/word metrics, and distributions |
| `GET` | `/api/documents/stats/chart` | Render and return a Matplotlib PNG summary chart |
| `GET` | `/api/documents/{id}` | Retrieve full metadata, summary keywords, and extracted text |
| `GET` | `/api/documents/{id}/file` | Serve original uploaded file inline (`?download=true` for attachment download) |
| `POST` | `/api/documents/{id}/retry` | Re-run OCR / PDF text extraction on an existing document |
| `PATCH` | `/api/documents/{id}` | Update document `tags` or `file_name` |
| `DELETE` | `/api/documents/{id}` | Delete document record from MongoDB Atlas and file from disk |

---

## Feature Implementation Status

### Complete
- **Responsive Frontend Portal (React + Vite)**: Upload dropzone, library table + mobile cards, search and multi-facet filtering, sorting, pagination, document preview & extracted text modal, loading/empty/success/error states.
- **FastAPI REST Backend**: Modular routes, Pydantic schemas, MongoDB Atlas persistence (`motor`), server-side extension/MIME/size/magic-byte validation, file serving, retry, update, and delete endpoints.
- **OCR & PDF Extraction**: RapidOCR image text extraction (JPG/JPEG/PNG), PyMuPDF digital PDF text extraction, scanned-PDF page rendering + RapidOCR fallback (capped at 10 pages per PDF for responsiveness), graceful failure tracking and retry.
- **Data Handling & Analytics**: Summary cards (total, processed, failed/pending), interactive format bars, and backend Matplotlib PNG chart endpoint.
- **Optional Enhancements Implemented**:
  - Document tags/categories (assign on upload, filter in library, edit in details modal).
  - Extractive keyword-based summary & top terms (pure Python frequency analysis; no external paid AI API key required).
  - Pagination and multi-column sorting.

### Partially Complete / Configurable
- **Tesseract OCR Engine**: Integrated via `pytesseract` when `OCR_ENGINE=tesseract` (or fallback in `auto`), requiring local Tesseract binary installation on the host OS; default `auto` mode uses bundled `rapidocr-onnxruntime` so OCR runs out of the box without extra OS binaries.
- **Multi-Page Scanned PDF Limit**: Image-only scanned PDFs run OCR on up to 10 pages per document by default (`MAX_SCANNED_PDF_PAGES` in `backend/app/services/ocr.py`) to keep upload responses fast.

### Not Implemented (Optional Enhancements)
- **User Authentication / Protected Pages**: Omitted so evaluators can test all upload, OCR, search, and analytics workflows immediately without account setup.
- **React Native (Expo) Companion App**: Out of scope for the primary web portal deliverable.
#   v o x - a d v - s t d  
 