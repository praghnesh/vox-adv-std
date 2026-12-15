from datetime import datetime, timezone
import math
import re
from typing import Literal, Optional

from bson import ObjectId
from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pymongo import ASCENDING, DESCENDING

from app.config import get_settings
from app.database import get_documents_collection
from app.models.document import (
    DeleteResponse,
    DocumentDetail,
    DocumentListResponse,
    DocumentStatsResponse,
    DocumentSummary,
    DocumentUpdateRequest,
    FileType,
    ProcessingStatus,
)
from app.services.analytics import compute_document_stats, generate_stats_chart_png
from app.services.ocr import extract_document_text, render_pdf_page_png
from app.services.storage import delete_stored_file, resolve_stored_file, validate_and_save_upload

router = APIRouter(prefix="/api/documents", tags=["Documents"])

SORT_FIELD_MAP = {
    "upload_date": "upload_date",
    "file_name": "file_name",
    "file_size": "file_size",
    "processing_status": "processing_status",
}


def _parse_object_id(document_id: str) -> ObjectId:
    if not ObjectId.is_valid(document_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document ID '{document_id}'.",
        )
    return ObjectId(document_id)


def _parse_tags(raw: Optional[str | list[str]]) -> list[str]:
    if not raw:
        return []
    parts = raw.split(",") if isinstance(raw, str) else raw
    seen: set[str] = set()
    cleaned: list[str] = []
    for part in parts:
        tag = str(part).strip().lower()
        if tag and tag not in seen:
            seen.add(tag)
            cleaned.append(tag[:40])
        if len(cleaned) >= 10:
            break
    return cleaned


def _build_text_preview(text: str, max_len: int = 180) -> str:
    compact = " ".join((text or "").split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3].rstrip() + "..."


def _serialize_summary(doc: dict) -> DocumentSummary:
    doc_id = str(doc["_id"])
    extracted = doc.get("extracted_text") or ""
    return DocumentSummary(
        id=doc_id,
        file_name=doc["file_name"],
        file_type=doc["file_type"],
        mime_type=doc["mime_type"],
        file_size=doc["file_size"],
        upload_date=doc["upload_date"],
        updated_at=doc.get("updated_at") or doc["upload_date"],
        processing_status=doc["processing_status"],
        tags=doc.get("tags") or [],
        word_count=doc.get("word_count", 0),
        character_count=doc.get("character_count", 0),
        ocr_method=doc.get("ocr_method"),
        ocr_note=doc.get("ocr_note"),
        page_count=doc.get("page_count", 1),
        error_message=doc.get("error_message"),
        text_preview=_build_text_preview(extracted),
        summary_keywords=doc.get("summary_keywords") or [],
    )


def _serialize_detail(doc: dict) -> DocumentDetail:
    summary = _serialize_summary(doc)
    return DocumentDetail(
        **summary.model_dump(),
        extracted_text=doc.get("extracted_text") or "",
        summary_text=doc.get("summary_text") or "",
        preview_url=f"/api/documents/{summary.id}/file",
        download_url=f"/api/documents/{summary.id}/file?download=true",
    )


async def _query_documents(
    search: Optional[str],
    file_type: Optional[str],
    processing_status: Optional[str],
    tag: Optional[str],
    sort_by: str,
    sort_order: str,
    page: int,
    limit: int,
) -> DocumentListResponse:
    collection = get_documents_collection()
    filters: dict = {}

    if search and search.strip():
        escaped = re.escape(search.strip())
        regex = {"$regex": escaped, "$options": "i"}
        filters["$or"] = [
            {"file_name": regex},
            {"extracted_text": regex},
            {"tags": regex},
        ]

    if file_type and file_type.lower() != "all":
        normalized_type = file_type.lower().strip()
        if normalized_type == "images":
            filters["file_type"] = {"$in": ["jpg", "jpeg", "png"]}
        elif normalized_type in {ft.value for ft in FileType}:
            filters["file_type"] = normalized_type
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file_type filter '{file_type}'.",
            )

    if processing_status and processing_status.lower() != "all":
        normalized_status = processing_status.lower().strip()
        if normalized_status == "pending_or_failed":
            filters["processing_status"] = {"$in": ["pending", "processing", "failed"]}
        elif normalized_status in {ps.value for ps in ProcessingStatus}:
            filters["processing_status"] = normalized_status
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status filter '{processing_status}'.",
            )

    if tag and tag.strip() and tag.lower() != "all":
        filters["tags"] = tag.strip().lower()

    sort_column = SORT_FIELD_MAP.get(sort_by, "upload_date")
    direction = ASCENDING if sort_order.lower() == "asc" else DESCENDING

    total = await collection.count_documents(filters)
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    skip = (page - 1) * limit

    cursor = (
        collection.find(filters)
        .sort(sort_column, direction)
        .skip(skip)
        .limit(limit)
    )
    docs = await cursor.to_list(length=limit)
    raw_tags = await collection.distinct("tags")
    available_tags = sorted({str(t).strip() for t in raw_tags if t and str(t).strip()})

    return DocumentListResponse(
        items=[_serialize_summary(doc) for doc in docs],
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
        available_tags=available_tags,
    )


async def _run_and_persist_extraction(
    collection,
    doc_id: ObjectId,
    file_path,
    file_type: FileType,
    settings,
) -> DocumentDetail:
    """Mark document as processing, execute OCR/PDF extraction, and persist results."""
    await collection.update_one(
        {"_id": doc_id},
        {
            "$set": {
                "processing_status": ProcessingStatus.PROCESSING.value,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )

    extraction = await run_in_threadpool(
        extract_document_text,
        file_path,
        file_type,
        settings.ocr_engine,
        settings.enable_scanned_pdf_ocr,
        settings.tesseract_cmd,
    )

    update_fields = {
        "processing_status": extraction.status.value,
        "extracted_text": extraction.extracted_text,
        "ocr_method": extraction.ocr_method,
        "ocr_note": extraction.ocr_note,
        "page_count": extraction.page_count,
        "error_message": extraction.error_message,
        "word_count": extraction.word_count,
        "character_count": extraction.character_count,
        "summary_keywords": extraction.summary_keywords,
        "summary_text": extraction.summary_text,
        "updated_at": datetime.now(timezone.utc),
    }
    await collection.update_one({"_id": doc_id}, {"$set": update_fields})

    updated_doc = await collection.find_one({"_id": doc_id})
    if updated_doc is None:
        raise HTTPException(status_code=500, detail="Failed to retrieve stored document record.")
    return _serialize_detail(updated_doc)


@router.post("/upload", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    tags: str = Form(default=""),
) -> DocumentDetail:
    """Validate, store, and run OCR/text extraction on an uploaded JPG, JPEG, PNG, or PDF."""
    settings = get_settings()
    collection = get_documents_collection()

    saved = await validate_and_save_upload(
        upload_file=file,
        upload_dir=settings.upload_path,
        max_size_bytes=settings.max_file_size_bytes,
    )

    now = datetime.now(timezone.utc)
    parsed_tags = _parse_tags(tags)
    initial_doc = {
        "file_name": saved.original_name,
        "stored_filename": saved.stored_filename,
        "file_type": saved.file_type.value,
        "mime_type": saved.mime_type,
        "file_size": saved.file_size,
        "upload_date": now,
        "updated_at": now,
        "processing_status": ProcessingStatus.PENDING.value,
        "tags": parsed_tags,
        "extracted_text": "",
        "word_count": 0,
        "character_count": 0,
        "ocr_method": None,
        "ocr_note": None,
        "page_count": 1,
        "error_message": None,
        "summary_keywords": [],
        "summary_text": "",
    }

    insert_res = await collection.insert_one(initial_doc)
    return await _run_and_persist_extraction(
        collection=collection,
        doc_id=insert_res.inserted_id,
        file_path=saved.file_path,
        file_type=saved.file_type,
        settings=settings,
    )


@router.get("/stats", response_model=DocumentStatsResponse)
async def get_document_stats() -> DocumentStatsResponse:
    """Return aggregated dashboard counts and analytics across all documents."""
    collection = get_documents_collection()
    return await compute_document_stats(collection)


@router.get("/stats/chart")
async def get_document_stats_chart() -> Response:
    """Generate and return a Matplotlib PNG summary chart of stored documents."""
    collection = get_documents_collection()
    stats = await compute_document_stats(collection)
    png_bytes = await run_in_threadpool(generate_stats_chart_png, stats)
    return Response(content=png_bytes, media_type="image/png")


@router.get("/search", response_model=DocumentListResponse)
async def search_documents(
    q: Optional[str] = Query(default=None, description="Search query for filename, text, or tags"),
    file_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    tag: Optional[str] = Query(default=None),
    sort_by: Literal["upload_date", "file_name", "file_size", "processing_status"] = Query(default="upload_date"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=12, ge=1, le=50),
) -> DocumentListResponse:
    """Search documents by extracted text, file name, type, status, and tags."""
    return await _query_documents(
        search=q,
        file_type=file_type,
        processing_status=status_filter,
        tag=tag,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        limit=limit,
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    search: Optional[str] = Query(default=None),
    file_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    tag: Optional[str] = Query(default=None),
    sort_by: Literal["upload_date", "file_name", "file_size", "processing_status"] = Query(default="upload_date"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=12, ge=1, le=50),
) -> DocumentListResponse:
    """Retrieve paginated documents with search, filtering, and sorting."""
    return await _query_documents(
        search=search,
        file_type=file_type,
        processing_status=status_filter,
        tag=tag,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        limit=limit,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
async def get_document_detail(document_id: str) -> DocumentDetail:
    """Fetch complete metadata and extracted text for a single document."""
    oid = _parse_object_id(document_id)
    collection = get_documents_collection()
    doc = await collection.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return _serialize_detail(doc)


async def _get_document_and_file(document_id: str):
    """Fetch a document record and verify its stored file exists on disk."""
    oid = _parse_object_id(document_id)
    collection = get_documents_collection()
    doc = await collection.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )

    settings = get_settings()
    file_path = resolve_stored_file(settings.upload_path, doc["stored_filename"])
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file is missing from disk.",
        )
    return oid, collection, doc, file_path, settings


@router.get("/{document_id}/file")
async def get_document_file(
    document_id: str,
    download: bool = Query(default=False),
) -> FileResponse:
    """Serve the original uploaded image or PDF for preview or download."""
    _, _, doc, file_path, _ = await _get_document_and_file(document_id)
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=file_path,
        media_type=doc["mime_type"],
        filename=doc["file_name"],
        content_disposition_type=disposition,
    )


@router.get("/{document_id}/preview")
async def get_document_preview_image(
    document_id: str,
    page: int = Query(default=1, ge=1),
):
    """Return a PNG preview image for PDFs (page-by-page) or serve the original image."""
    _, _, doc, file_path, _ = await _get_document_and_file(document_id)

    if doc["file_type"] != FileType.PDF.value:
        return FileResponse(path=file_path, media_type=doc["mime_type"])

    try:
        png_bytes = await run_in_threadpool(render_pdf_page_png, file_path, page)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not render PDF preview: {exc}",
        ) from exc

    return Response(content=png_bytes, media_type="image/png")


@router.post("/{document_id}/retry", response_model=DocumentDetail)
async def retry_document_extraction(document_id: str) -> DocumentDetail:
    """Retry OCR or PDF text extraction for an existing document."""
    oid, collection, doc, file_path, settings = await _get_document_and_file(document_id)
    return await _run_and_persist_extraction(
        collection=collection,
        doc_id=oid,
        file_path=file_path,
        file_type=FileType(doc["file_type"]),
        settings=settings,
    )


@router.patch("/{document_id}", response_model=DocumentDetail)
async def update_document_metadata(
    document_id: str,
    payload: DocumentUpdateRequest,
) -> DocumentDetail:
    """Update editable metadata such as tags or display file name."""
    oid = _parse_object_id(document_id)
    collection = get_documents_collection()

    updates: dict = {"updated_at": datetime.now(timezone.utc)}
    if payload.tags is not None:
        updates["tags"] = _parse_tags(payload.tags)
    if payload.file_name is not None:
        clean_name = payload.file_name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="file_name cannot be empty.",
            )
        updates["file_name"] = clean_name

    updated_doc = await collection.find_one_and_update(
        {"_id": oid},
        {"$set": updates},
        return_document=True,
    )
    if updated_doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )
    return _serialize_detail(updated_doc)


@router.delete("/{document_id}", response_model=DeleteResponse)
async def delete_document(document_id: str) -> DeleteResponse:
    """Delete a document record from MongoDB Atlas and remove its stored file."""
    oid = _parse_object_id(document_id)
    collection = get_documents_collection()
    doc = await collection.find_one({"_id": oid})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found.",
        )

    settings = get_settings()
    delete_stored_file(settings.upload_path, doc.get("stored_filename", ""))
    await collection.delete_one({"_id": oid})

    return DeleteResponse(
        deleted=True,
        id=document_id,
        file_name=doc["file_name"],
    )
