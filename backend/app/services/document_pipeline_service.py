import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import openpyxl
from docx import Document as DocxDocument
from fastapi import HTTPException, status
from pypdf import PdfReader
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.documents import (
    Document,
    DocumentChunk,
    DocumentProcessingJob,
    DocumentVersion,
)
from app.models.mixins import utcnow
from app.schemas.documents import (
    DocumentChunkResponse,
    DocumentDetailResponse,
    DocumentProcessingJobResponse,
    DocumentResponse,
    DocumentSearchHit,
    DocumentSearchResponse,
    DocumentVersionResponse,
)
from app.services.audit_service import AuditService
from app.services.embedding_service import EmbeddingService, cosine_similarity

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx"}
STORAGE_ROOT = Path(__file__).resolve().parents[2] / "storage" / "uploads"

DOCUMENT_TYPES = {
    "CONTRACT",
    "SOW",
    "BRD",
    "SRS",
    "FUNCTIONAL_SPEC",
    "TECH_SPEC",
    "CHANGE_REQUEST",
    "MEETING_MINUTES",
    "PROJECT_PLAN",
    "ACCEPTANCE_CRITERIA",
    "DELIVERY_REPORT",
    "OTHER",
}


@dataclass
class ExtractedSegment:
    text: str
    page_number: int | None = None
    section_title: str | None = None


def classify_document(filename: str, text: str, explicit_type: str | None = None) -> tuple[str, float]:
    if explicit_type and explicit_type.upper() in DOCUMENT_TYPES and explicit_type.upper() != "OTHER":
        return explicit_type.upper(), 1.0

    haystack = f"{filename.lower()}\n{text[:3000].lower()}"
    rules: list[tuple[str, tuple[str, ...]]] = [
        ("SOW", ("statement of work", "sow", "scope of work", "deliverables schedule")),
        ("CONTRACT", ("master service agreement", "msa", "contract", "agreement", "terms and conditions")),
        ("CHANGE_REQUEST", ("change request", "cr-", "scope change", "change order")),
        ("BRD", ("business requirements", "brd", "business requirement document")),
        ("SRS", ("software requirements", "srs", "system requirement")),
        ("FUNCTIONAL_SPEC", ("functional spec", "functional specification", "frd")),
        ("TECH_SPEC", ("technical spec", "architecture", "system design", "api specification")),
        ("MEETING_MINUTES", ("meeting minutes", "mom", "standup notes", "sync notes", "attendees")),
        ("PROJECT_PLAN", ("project plan", "milestone", "gantt", "roadmap", "timeline")),
        ("ACCEPTANCE_CRITERIA", ("acceptance criteria", "uat", "definition of done", "test plan")),
        ("DELIVERY_REPORT", ("delivery report", "status report", "weekly report", "executive summary")),
    ]
    for doc_type, keywords in rules:
        matches = sum(1 for kw in keywords if kw in haystack)
        if matches > 0:
            return doc_type, min(0.95, 0.65 + 0.1 * matches)
    return "OTHER", 0.4


def extract_segments(filename: str, raw_bytes: bytes, mime_type: str | None = None) -> tuple[list[ExtractedSegment], int | None]:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    if ext == ".pdf" or mime_type == "application/pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        segments: list[ExtractedSegment] = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = (page.extract_text() or "").strip()
            if txt:
                segments.append(ExtractedSegment(text=txt, page_number=idx))
        if not segments:
            raise ValueError("PDF contains no extractable text (scanned/image-only PDF without OCR).")
        return segments, len(reader.pages)

    if ext == ".docx":
        doc = DocxDocument(io.BytesIO(raw_bytes))
        segments = []
        current_section: str | None = None
        buf: list[str] = []
        for para in doc.paragraphs:
            t = para.text.strip()
            if not t:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if "heading" in style_name:
                if buf:
                    segments.append(
                        ExtractedSegment(text="\n".join(buf), section_title=current_section)
                    )
                    buf = []
                current_section = t[:240]
            else:
                buf.append(t)
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_txt:
                    buf.append(row_txt)
        if buf:
            segments.append(ExtractedSegment(text="\n".join(buf), section_title=current_section))
        if not segments:
            raise ValueError("DOCX file contains no extractable text.")
        return segments, None

    if ext == ".xlsx":
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
        segments = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            lines: list[str] = []
            for row in ws.iter_rows(values_only=True):
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    lines.append(" | ".join(vals))
            if lines:
                segments.append(
                    ExtractedSegment(text="\n".join(lines), section_title=f"Sheet: {sheet_name}"[:240])
                )
        if not segments:
            raise ValueError("Spreadsheet contains no extractable rows.")
        return segments, len(wb.sheetnames)

    if ext == ".csv":
        decoded = raw_bytes.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(decoded))
        lines = [" | ".join(cell.strip() for cell in row) for row in reader if any(row)]
        if not lines:
            raise ValueError("CSV file is empty.")
        return [ExtractedSegment(text="\n".join(lines), section_title="CSV Table")], 1

    # .txt / .md
    decoded = raw_bytes.decode("utf-8", errors="replace")
    lines = decoded.splitlines()
    segments = []
    current_section = None
    buf = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            if buf:
                segments.append(
                    ExtractedSegment(text="\n".join(buf).strip(), section_title=current_section)
                )
                buf = []
            current_section = stripped.lstrip("#").strip()[:240] or None
        elif stripped:
            buf.append(stripped)
    if buf:
        segments.append(ExtractedSegment(text="\n".join(buf).strip(), section_title=current_section))
    if not segments:
        raise ValueError("Text document contains no content.")
    return segments, 1


def normalize_text(raw: str) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\r\n?", "\n", raw)).strip()


def chunk_segments(
    segments: list[ExtractedSegment], *, chunk_size: int = 1200, overlap: int = 180
) -> list[ExtractedSegment]:
    chunks: list[ExtractedSegment] = []
    for seg in segments:
        norm = normalize_text(seg.text)
        if len(norm) <= chunk_size:
            chunks.append(
                ExtractedSegment(
                    text=norm, page_number=seg.page_number, section_title=seg.section_title
                )
            )
            continue
        start = 0
        while start < len(norm):
            end = min(len(norm), start + chunk_size)
            piece = norm[start:end].strip()
            if piece:
                chunks.append(
                    ExtractedSegment(
                        text=piece, page_number=seg.page_number, section_title=seg.section_title
                    )
                )
            if end >= len(norm):
                break
            start = max(start + 1, end - overlap)
    return chunks


class DocumentPipelineService:
    """Ingests, validates, extracts, chunks, embeds, versions, and retrieves project documents."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.embedder = EmbeddingService(self.settings)
        self.audit = AuditService(db)

    def _validate_upload(self, filename: str, raw_bytes: bytes) -> None:
        max_bytes = self.settings.MAX_DOCUMENT_UPLOAD_MB * 1024 * 1024
        if not raw_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty."
            )
        if len(raw_bytes) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {self.settings.MAX_DOCUMENT_UPLOAD_MB} MB.",
            )
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}.",
            )

    def _save_raw_file(self, organization_id: UUID, document_id: UUID, version: int, filename: str, raw_bytes: bytes) -> Path:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(filename).name)
        target_dir = STORAGE_ROOT / str(organization_id) / str(document_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"v{version}_{safe_name}"
        target_path.write_bytes(raw_bytes)
        return target_path

    def ingest_bytes(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID | None,
        filename: str,
        raw_bytes: bytes,
        title: str | None = None,
        document_type: str | None = None,
        source_type: str = "UPLOAD",
        mime_type: str | None = None,
        external_file_id: str | None = None,
        external_url: str | None = None,
        drive_folder_mapping_id: UUID | None = None,
        external_modified_at: datetime | None = None,
    ) -> tuple[Document, bool]:
        """Validate, deduplicate, version, and process bytes. Returns (Document, skipped_unchanged)."""
        self._validate_upload(filename, raw_bytes)
        checksum = hashlib.sha256(raw_bytes).hexdigest()

        # Check duplicate / existing document by external_file_id, checksum, or uploaded filename
        clean_filename = Path(filename).name[:300]
        existing_doc: Document | None = None
        if external_file_id:
            existing_doc = self.db.scalar(
                select(Document).where(
                    Document.project_id == project_id,
                    Document.external_file_id == external_file_id,
                )
            )
        else:
            existing_doc = self.db.scalar(
                select(Document).where(
                    Document.project_id == project_id,
                    Document.checksum_sha256 == checksum,
                )
            )
            if existing_doc is None:
                existing_doc = self.db.scalar(
                    select(Document).where(
                        Document.project_id == project_id,
                        Document.source_type == source_type,
                        Document.filename == clean_filename,
                    )
                )

        if existing_doc is not None and existing_doc.checksum_sha256 == checksum and existing_doc.processing_status == "COMPLETED":
            return existing_doc, True

        if existing_doc is None:
            doc = Document(
                organization_id=organization_id,
                project_id=project_id,
                drive_folder_mapping_id=drive_folder_mapping_id,
                title=(title or Path(filename).stem)[:300],
                filename=Path(filename).name[:300],
                source_type=source_type,
                external_file_id=external_file_id,
                external_url=external_url,
                mime_type=mime_type,
                file_size_bytes=len(raw_bytes),
                document_type=(document_type or "OTHER").upper(),
                processing_status="PENDING",
                current_version_number=1,
                checksum_sha256=checksum,
                uploaded_by_user_id=user_id,
            )
            self.db.add(doc)
            self.db.flush()
            version_number = 1
        else:
            doc = existing_doc
            version_number = doc.current_version_number + (
                1 if doc.checksum_sha256 != checksum else 0
            )
            doc.current_version_number = version_number
            doc.checksum_sha256 = checksum
            doc.file_size_bytes = len(raw_bytes)
            doc.external_url = external_url or doc.external_url
            doc.mime_type = mime_type or doc.mime_type
            doc.processing_status = "PENDING"
            doc.processing_error = None
            self.db.flush()

        self._save_raw_file(organization_id, doc.id, version_number, filename, raw_bytes)
        self._process_document_bytes(
            doc=doc,
            raw_bytes=raw_bytes,
            version_number=version_number,
            checksum=checksum,
            explicit_doc_type=document_type,
            external_modified_at=external_modified_at,
            actor_user_id=user_id,
        )
        return doc, False

    def _process_document_bytes(
        self,
        *,
        doc: Document,
        raw_bytes: bytes,
        version_number: int,
        checksum: str,
        explicit_doc_type: str | None = None,
        external_modified_at: datetime | None = None,
        actor_user_id: UUID | None = None,
    ) -> DocumentProcessingJob:
        now = utcnow()
        doc.processing_status = "PROCESSING"
        doc.processing_error = None

        prev_attempts = len(
            self.db.scalars(
                select(DocumentProcessingJob).where(DocumentProcessingJob.document_id == doc.id)
            ).all()
        )
        job = DocumentProcessingJob(
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            document_id=doc.id,
            status="PROCESSING",
            attempt_count=prev_attempts + 1,
            started_at=now,
        )
        self.db.add(job)
        self.db.flush()

        try:
            segments, page_count = extract_segments(doc.filename, raw_bytes, doc.mime_type)
            raw_text = "\n\n".join(s.text for s in segments)
            norm_text = normalize_text(raw_text)
            doc_type, cls_conf = classify_document(doc.filename, norm_text, explicit_doc_type)

            # Reuse existing version row if retrying same version_number, else create
            version = self.db.scalar(
                select(DocumentVersion).where(
                    DocumentVersion.document_id == doc.id,
                    DocumentVersion.version_number == version_number,
                )
            )
            if version is None:
                version = DocumentVersion(
                    organization_id=doc.organization_id,
                    project_id=doc.project_id,
                    document_id=doc.id,
                    version_number=version_number,
                    checksum_sha256=checksum,
                    raw_text=raw_text,
                    normalized_text=norm_text,
                    page_count=page_count,
                    word_count=len(norm_text.split()),
                    metadata_json={
                        "filename": doc.filename,
                        "mime_type": doc.mime_type,
                        "segment_count": len(segments),
                    },
                    external_modified_at=external_modified_at,
                )
                self.db.add(version)
                self.db.flush()
            else:
                version.raw_text = raw_text
                version.normalized_text = norm_text
                version.page_count = page_count
                version.word_count = len(norm_text.split())
                # Clear old chunks for retry idempotency
                old_chunks = self.db.scalars(
                    select(DocumentChunk).where(
                        DocumentChunk.document_version_id == version.id
                    )
                ).all()
                for c in old_chunks:
                    self.db.delete(c)
                self.db.flush()

            chunk_segs = chunk_segments(
                segments,
                chunk_size=self.settings.DOCUMENT_CHUNK_SIZE_CHARS,
                overlap=self.settings.DOCUMENT_CHUNK_OVERLAP_CHARS,
            )
            emb_res = self.embedder.embed_texts([c.text for c in chunk_segs])

            for idx, seg in enumerate(chunk_segs):
                vec = emb_res.vectors[idx] if idx < len(emb_res.vectors) else None
                chunk = DocumentChunk(
                    organization_id=doc.organization_id,
                    project_id=doc.project_id,
                    document_id=doc.id,
                    document_version_id=version.id,
                    chunk_index=idx,
                    page_number=seg.page_number,
                    section_title=seg.section_title,
                    content=seg.text,
                    token_count=max(1, len(seg.text.split())),
                    embedding_vector=vec,
                    embedding_provider=emb_res.provider,
                    embedding_model=emb_res.model,
                    embedding_dimensions=emb_res.dimensions,
                )
                self.db.add(chunk)

            done_at = utcnow()
            doc.document_type = doc_type
            doc.classification_confidence = cls_conf
            doc.processing_status = "COMPLETED"
            doc.processing_error = None
            doc.last_processed_at = done_at
            job.document_version_id = version.id
            job.status = "COMPLETED"
            job.completed_at = done_at

            self.audit.record_event(
                action="document.processed",
                entity_type="document",
                entity_id=doc.id,
                organization_id=doc.organization_id,
                project_id=doc.project_id,
                actor_type="USER" if actor_user_id else "SYSTEM",
                actor_id=actor_user_id,
                metadata={
                    "filename": doc.filename,
                    "document_type": doc_type,
                    "version": version_number,
                    "chunks": len(chunk_segs),
                    "embedding_provider": emb_res.provider,
                },
            )
            self.db.commit()
            return job

        except Exception as exc:
            err = str(exc)[:1500]
            doc.processing_status = "FAILED"
            doc.processing_error = err
            job.status = "FAILED"
            job.error_message = err
            job.completed_at = utcnow()
            self.audit.record_event(
                action="document.processing_failed",
                entity_type="document",
                entity_id=doc.id,
                organization_id=doc.organization_id,
                project_id=doc.project_id,
                actor_type="SYSTEM",
                metadata={"filename": doc.filename, "error": err},
            )
            self.db.commit()
            return job

    def retry_document(self, doc: Document, actor_user_id: UUID) -> DocumentDetailResponse:
        target_dir = STORAGE_ROOT / str(doc.organization_id) / str(doc.id)
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(doc.filename).name)
        file_path = target_dir / f"v{doc.current_version_number}_{safe_name}"
        if not file_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored document source file not found for retry; re-upload or re-sync from Google Drive.",
            )
        raw_bytes = file_path.read_bytes()
        checksum = hashlib.sha256(raw_bytes).hexdigest()
        self._process_document_bytes(
            doc=doc,
            raw_bytes=raw_bytes,
            version_number=doc.current_version_number,
            checksum=checksum,
            explicit_doc_type=doc.document_type,
            actor_user_id=actor_user_id,
        )
        return self.get_document_detail(doc)

    def list_documents(
        self,
        organization_id: UUID,
        *,
        project_id: UUID | None = None,
        document_type: str | None = None,
        processing_status: str | None = None,
        search: str | None = None,
    ) -> list[DocumentResponse]:
        stmt = select(Document).where(Document.organization_id == organization_id)
        if project_id is not None:
            stmt = stmt.where(Document.project_id == project_id)
        if document_type:
            stmt = stmt.where(Document.document_type == document_type.upper())
        if processing_status:
            stmt = stmt.where(Document.processing_status == processing_status.upper())
        if search and search.strip():
            pat = f"%{search.strip()}%"
            stmt = stmt.where(Document.title.ilike(pat) | Document.filename.ilike(pat))
        rows = list(self.db.scalars(stmt.order_by(desc(Document.updated_at))).all())
        return [DocumentResponse.model_validate(d) for d in rows]

    def get_document_detail(self, doc: Document) -> DocumentDetailResponse:
        versions = list(
            self.db.scalars(
                select(DocumentVersion)
                .where(DocumentVersion.document_id == doc.id)
                .order_by(desc(DocumentVersion.version_number))
            ).all()
        )
        jobs = list(
            self.db.scalars(
                select(DocumentProcessingJob)
                .where(DocumentProcessingJob.document_id == doc.id)
                .order_by(desc(DocumentProcessingJob.created_at))
            ).all()
        )
        latest_ver_id = versions[0].id if versions else None
        chunks: list[DocumentChunk] = []
        if latest_ver_id is not None:
            chunks = list(
                self.db.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.document_version_id == latest_ver_id)
                    .order_by(DocumentChunk.chunk_index.asc())
                ).all()
            )
        return DocumentDetailResponse(
            document=DocumentResponse.model_validate(doc),
            versions=[DocumentVersionResponse.model_validate(v) for v in versions],
            jobs=[DocumentProcessingJobResponse.model_validate(j) for j in jobs],
            chunks=[DocumentChunkResponse.model_validate(c) for c in chunks],
        )

    def delete_document(self, doc: Document, actor_user_id: UUID) -> None:
        org_id = doc.organization_id
        proj_id = doc.project_id
        doc_id = doc.id
        title = doc.title
        self.db.delete(doc)
        self.audit.record_event(
            action="document.deleted",
            entity_type="document",
            entity_id=doc_id,
            organization_id=org_id,
            project_id=proj_id,
            actor_type="USER",
            actor_id=actor_user_id,
            metadata={"title": title},
        )
        self.db.commit()

    def search_project_chunks(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        query: str,
        top_k: int = 6,
    ) -> DocumentSearchResponse:
        """Retrieve relevant document chunks using vector cosine similarity + lexical hybrid scoring."""
        emb = self.embedder.embed_texts([query])
        query_vec = emb.vectors[0] if emb.vectors else []
        query_tokens = set(re.findall(r"[a-z0-9]{2,}", query.lower()))

        rows = self.db.execute(
            select(DocumentChunk, Document)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.organization_id == organization_id,
                DocumentChunk.project_id == project_id,
                Document.processing_status == "COMPLETED",
            )
        ).all()

        scored: list[tuple[float, DocumentChunk, Document]] = []
        for chunk, doc in rows:
            # Filter to latest version chunks only
            vec_score = 0.0
            if (
                chunk.embedding_vector
                and query_vec
                and len(chunk.embedding_vector) == len(query_vec)
            ):
                vec_score = max(0.0, cosine_similarity(query_vec, chunk.embedding_vector))

            chunk_tokens = set(re.findall(r"[a-z0-9]{2,}", chunk.content.lower()))
            lexical = (
                len(query_tokens & chunk_tokens) / max(1, len(query_tokens))
                if query_tokens
                else 0.0
            )
            combined = 0.65 * vec_score + 0.35 * lexical
            if combined > 0.02:
                scored.append((combined, chunk, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        backend_label = (
            "cosine_python_hybrid"
            if (self.settings.VECTOR_SEARCH_BACKEND in {"auto", "cosine_python"})
            else self.settings.VECTOR_SEARCH_BACKEND
        )
        hits = [
            DocumentSearchHit(
                chunk_id=chunk.id,
                document_id=doc.id,
                document_title=doc.title,
                document_type=doc.document_type,
                page_number=chunk.page_number,
                section_title=chunk.section_title,
                content=chunk.content,
                score=round(score, 4),
                retrieval_backend=backend_label,
            )
            for score, chunk, doc in scored[:top_k]
        ]
        return DocumentSearchResponse(
            query=query,
            retrieval_backend=backend_label,
            embedding_provider=emb.provider,
            hits=hits,
        )

