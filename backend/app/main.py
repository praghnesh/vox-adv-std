from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import db_manager
from app.models.document import HealthResponse
from app.routes.documents import router as documents_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MongoDB Atlas connection and storage directory on startup."""
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    await db_manager.connect()
    try:
        yield
    finally:
        await db_manager.disconnect()


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "REST API for uploading images and PDFs, running OCR/text extraction, "
        "storing metadata in MongoDB Atlas, searching extracted text, and viewing analytics."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router)


@app.get("/", tags=["System"])
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    connected = await db_manager.ping()
    return HealthResponse(
        status="ok" if connected else "degraded",
        database_connected=connected,
        database_name=settings.mongodb_db_name,
        ocr_engine=settings.ocr_engine,
        scanned_pdf_ocr_enabled=settings.enable_scanned_pdf_ocr,
    )
