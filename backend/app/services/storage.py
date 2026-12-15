from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.models.document import FileType

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}

EXTENSION_TO_MIME = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
}

ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/pjpeg",
    "image/png",
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",  # Verified via magic bytes below
}

CHUNK_SIZE = 64 * 1024  # 64 KB


@dataclass(frozen=True)
class SavedUpload:
    """Result of validating and persisting an uploaded file."""

    original_name: str
    stored_filename: str
    file_path: Path
    file_type: FileType
    mime_type: str
    file_size: int


def _matches_magic_bytes(file_type: FileType, header: bytes) -> bool:
    if file_type in (FileType.JPG, FileType.JPEG):
        return header.startswith(b"\xff\xd8\xff")
    if file_type == FileType.PNG:
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if file_type == FileType.PDF:
        return b"%PDF-" in header[:1024]
    return False


async def validate_and_save_upload(
    upload_file: UploadFile,
    upload_dir: Path,
    max_size_bytes: int,
) -> SavedUpload:
    """Validate file extension, MIME type, size, and signature, then persist to disk."""
    raw_name = (upload_file.filename or "").strip()
    clean_name = Path(raw_name).name
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is missing a valid filename.",
        )

    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Unsupported file extension '{ext or 'none'}'. "
                "Allowed formats are JPG, JPEG, PNG, and PDF."
            ),
        )

    content_type = (upload_file.content_type or "").lower().split(";")[0].strip()
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Unsupported MIME type '{content_type}'. "
                "Allowed formats are JPG, JPEG, PNG, and PDF."
            ),
        )

    file_type = FileType(ext.lstrip("."))
    canonical_mime = EXTENSION_TO_MIME[file_type.value]

    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await upload_file.read(CHUNK_SIZE)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_size_bytes:
            max_mb = round(max_size_bytes / (1024 * 1024), 2)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File '{clean_name}' exceeds the maximum allowed size of {max_mb:g} MB.",
            )
        chunks.append(chunk)

    if total_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{clean_name}' is empty (0 bytes).",
        )

    payload = b"".join(chunks)
    if not _matches_magic_bytes(file_type, payload[:1024]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"File '{clean_name}' content does not match a valid {file_type.value.upper()} file header."
            ),
        )

    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}{ext}"
    destination = (upload_dir / stored_filename).resolve()
    destination.write_bytes(payload)

    return SavedUpload(
        original_name=clean_name,
        stored_filename=stored_filename,
        file_path=destination,
        file_type=file_type,
        mime_type=canonical_mime,
        file_size=total_size,
    )


def resolve_stored_file(upload_dir: Path, stored_filename: str) -> Path:
    """Safely resolve a stored filename inside upload_dir."""
    base_dir = upload_dir.resolve()
    target = (base_dir / stored_filename).resolve()
    if base_dir not in target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid stored file path.",
        )
    return target


def delete_stored_file(upload_dir: Path, stored_filename: str) -> None:
    """Delete a persisted upload from disk if present."""
    if not stored_filename:
        return
    try:
        target = resolve_stored_file(upload_dir, stored_filename)
        if target.exists() and target.is_file():
            target.unlink()
    except HTTPException:
        return
