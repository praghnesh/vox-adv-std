from typing import Optional

import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, TEXT

from app.config import get_settings


class DatabaseManager:
    """Manages the async MongoDB Atlas client and collection lifecycle."""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None

    async def connect(self) -> None:
        settings = get_settings()
        if not settings.mongodb_uri:
            raise RuntimeError(
                "MONGODB_URI is not configured. Add it to backend/.env before starting the server."
            )

        client_kwargs: dict = {"serverSelectionTimeoutMS": 8000}
        if settings.mongodb_uri.startswith("mongodb+srv://") or "tls=true" in settings.mongodb_uri.lower():
            client_kwargs["tlsCAFile"] = certifi.where()

        self.client = AsyncIOMotorClient(settings.mongodb_uri, **client_kwargs)
        self.db = self.client[settings.mongodb_db_name]

        await self.client.admin.command("ping")
        await self._ensure_indexes()

    async def _ensure_indexes(self) -> None:
        if self.db is None:
            return
        collection = self.db["documents"]
        await collection.create_index([("upload_date", DESCENDING)])
        await collection.create_index([("file_type", ASCENDING)])
        await collection.create_index([("processing_status", ASCENDING)])
        await collection.create_index([("tags", ASCENDING)])
        await collection.create_index(
            [("file_name", TEXT), ("extracted_text", TEXT), ("tags", TEXT)],
            name="documents_text_idx",
        )

    async def disconnect(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None

    async def ping(self) -> bool:
        if self.client is None:
            return False
        try:
            result = await self.client.admin.command("ping")
            return bool(result.get("ok") == 1)
        except Exception:
            return False


db_manager = DatabaseManager()


def get_documents_collection() -> AsyncIOMotorCollection:
    """Return the MongoDB collection storing document metadata and extracted text."""
    if db_manager.db is None:
        raise RuntimeError("Database connection is not initialized.")
    return db_manager.db["documents"]
