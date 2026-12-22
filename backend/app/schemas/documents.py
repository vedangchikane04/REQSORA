from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import OrmBaseModel, TimestampedSchema


class DocumentVersionResponse(OrmBaseModel):
    id: UUID
    document_id: UUID
    version_number: int
    checksum_sha256: str
    page_count: int | None
    word_count: int
    metadata_json: dict[str, Any] | None
    external_modified_at: datetime | None
    created_at: datetime


class DocumentProcessingJobResponse(TimestampedSchema):
    document_id: UUID
    document_version_id: UUID | None
    status: str
    attempt_count: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None


class DocumentChunkResponse(OrmBaseModel):
    id: UUID
    document_id: UUID
    document_version_id: UUID
    chunk_index: int
    page_number: int | None
    section_title: str | None
    content: str
    token_count: int
    embedding_provider: str | None
    embedding_model: str | None
    embedding_dimensions: int | None
    created_at: datetime


class DocumentResponse(TimestampedSchema):
    organization_id: UUID
    project_id: UUID
    drive_folder_mapping_id: UUID | None
    title: str
    filename: str
    source_type: str
    external_file_id: str | None
    external_url: str | None
    mime_type: str | None
    file_size_bytes: int
    document_type: str
    classification_confidence: float | None
    processing_status: str
    processing_error: str | None
    current_version_number: int
    checksum_sha256: str | None
    uploaded_by_user_id: UUID | None
    last_processed_at: datetime | None


class DocumentDetailResponse(BaseModel):
    document: DocumentResponse
    versions: list[DocumentVersionResponse]
    jobs: list[DocumentProcessingJobResponse]
    chunks: list[DocumentChunkResponse]


class DocumentSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=25)


class DocumentSearchHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_title: str
    document_type: str
    page_number: int | None
    section_title: str | None
    content: str
    score: float
    retrieval_backend: str


class DocumentSearchResponse(BaseModel):
    query: str
    retrieval_backend: str
    embedding_provider: str
    hits: list[DocumentSearchHit]
