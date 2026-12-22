from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    OrganizationContext,
    ProjectContext,
    require_active_org_permission,
    require_project_permission,
)
from app.core.database import SessionLocal, get_db
from app.models.documents import Document
from app.schemas.common import MessageResponse
from app.schemas.documents import (
    DocumentDetailResponse,
    DocumentResponse,
    DocumentSearchRequest,
    DocumentSearchResponse,
)
from app.services.document_pipeline_service import DocumentPipelineService

router = APIRouter(tags=["Documents"])


def _get_scoped_document(
    document_id: UUID, organization_id: UUID, db: Session
) -> Document:
    doc = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
        )
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
        )
    return doc


@router.get("/documents", response_model=list[DocumentResponse])
def list_organization_documents(
    project_id: UUID | None = Query(default=None),
    document_type: str | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    ctx: OrganizationContext = Depends(require_active_org_permission("document:read")),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    return DocumentPipelineService(db).list_documents(
        ctx.organization.id,
        project_id=project_id,
        document_type=document_type,
        processing_status=processing_status,
        search=search,
    )


@router.get("/projects/{project_id}/documents", response_model=list[DocumentResponse])
def list_project_documents(
    project_id: UUID,
    document_type: str | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    ctx: ProjectContext = Depends(require_project_permission("document:read")),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    return DocumentPipelineService(db).list_documents(
        ctx.project.organization_id,
        project_id=project_id,
        document_type=document_type,
        processing_status=processing_status,
        search=search,
    )


@router.post(
    "/projects/{project_id}/documents/upload",
    response_model=DocumentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_project_document(
    project_id: UUID,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    document_type: str | None = Form(default=None),
    ctx: ProjectContext = Depends(require_project_permission("document:create")),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    raw_bytes = await file.read()
    service = DocumentPipelineService(db)
    doc, _ = service.ingest_bytes(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        user_id=ctx.user.id,
        filename=file.filename or "document.txt",
        raw_bytes=raw_bytes,
        title=title,
        document_type=document_type,
        source_type="UPLOAD",
        mime_type=file.content_type,
    )
    return service.get_document_detail(doc)


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail(
    document_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("document:read")),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    doc = _get_scoped_document(document_id, ctx.organization.id, db)
    return DocumentPipelineService(db).get_document_detail(doc)


def _bg_retry_document(document_id: UUID, user_id: UUID) -> None:
    db = SessionLocal()
    try:
        doc = db.get(Document, document_id)
        if doc is not None:
            DocumentPipelineService(db).retry_document(doc, user_id)
    finally:
        db.close()


@router.post("/documents/{document_id}/retry", response_model=DocumentDetailResponse)
def retry_document_processing(
    document_id: UUID,
    background: bool = Query(default=False),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    ctx: OrganizationContext = Depends(require_active_org_permission("document:create")),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    doc = _get_scoped_document(document_id, ctx.organization.id, db)
    if background:
        doc.processing_status = "PENDING"
        db.commit()
        background_tasks.add_task(_bg_retry_document, doc.id, ctx.user.id)
        return DocumentPipelineService(db).get_document_detail(doc)
    return DocumentPipelineService(db).retry_document(doc, ctx.user.id)


@router.delete("/documents/{document_id}", response_model=MessageResponse)
def delete_document(
    document_id: UUID,
    ctx: OrganizationContext = Depends(require_active_org_permission("document:delete")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    doc = _get_scoped_document(document_id, ctx.organization.id, db)
    DocumentPipelineService(db).delete_document(doc, ctx.user.id)
    return MessageResponse(message="Document deleted.")


@router.post(
    "/projects/{project_id}/documents/search",
    response_model=DocumentSearchResponse,
)
def search_project_documents(
    project_id: UUID,
    payload: DocumentSearchRequest,
    ctx: ProjectContext = Depends(require_project_permission("document:read")),
    db: Session = Depends(get_db),
) -> DocumentSearchResponse:
    return DocumentPipelineService(db).search_project_chunks(
        organization_id=ctx.project.organization_id,
        project_id=project_id,
        query=payload.query,
        top_k=payload.top_k,
    )
