from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ProcessingStatus(str, Enum):
    """Lifecycle states of document OCR/text extraction."""

    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class FileType(str, Enum):
    """Supported document and image extensions."""

    JPG = "jpg"
    JPEG = "jpeg"
    PNG = "png"
    PDF = "pdf"


class DocumentSummary(BaseModel):
    """Lightweight document representation returned in list and search views."""

    id: str
    file_name: str
    file_type: FileType
    mime_type: str
    file_size: int
    upload_date: datetime
    updated_at: datetime
    processing_status: ProcessingStatus
    tags: list[str] = Field(default_factory=list)
    word_count: int = 0
    character_count: int = 0
    ocr_method: Optional[str] = None
    ocr_note: Optional[str] = None
    page_count: int = 1
    error_message: Optional[str] = None
    text_preview: str = ""
    summary_keywords: list[str] = Field(default_factory=list)


class DocumentDetail(DocumentSummary):
    """Full document record including extracted text and preview links."""

    extracted_text: str = ""
    summary_text: str = ""
    preview_url: str
    download_url: str


class DocumentListResponse(BaseModel):
    """Paginated response for document list and search queries."""

    items: list[DocumentSummary]
    total: int
    page: int
    limit: int
    total_pages: int
    available_tags: list[str] = Field(default_factory=list)


class DocumentUpdateRequest(BaseModel):
    """Editable metadata fields for an existing document."""

    tags: Optional[list[str]] = None
    file_name: Optional[str] = Field(default=None, min_length=1, max_length=255)


class DailyUploadPoint(BaseModel):
    """Upload counts grouped by UTC date."""

    date: str
    count: int


class DocumentStatsResponse(BaseModel):
    """Aggregated analytics and summary counts across stored documents."""

    total_documents: int
    processed_count: int
    failed_count: int
    pending_count: int
    failed_or_pending_count: int
    total_storage_bytes: int
    total_words_extracted: int
    by_file_type: dict[str, int]
    by_status: dict[str, int]
    recent_uploads: list[DailyUploadPoint]


class DeleteResponse(BaseModel):
    """Confirmation payload after deleting a document."""

    deleted: bool
    id: str
    file_name: str


class HealthResponse(BaseModel):
    """API and MongoDB Atlas health check payload."""

    status: str
    database_connected: bool
    database_name: str
    ocr_engine: str
    scanned_pdf_ocr_enabled: bool
