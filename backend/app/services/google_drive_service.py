from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.encryption import decrypt_secret, encrypt_secret
from app.models.documents import Document, DriveFolderMapping, GoogleDriveConnection
from app.models.mixins import ensure_utc, utcnow
from app.schemas.integrations import (
    DriveFolderMappingCreateRequest,
    DriveFolderMappingResponse,
    DriveSyncResult,
    GoogleDriveConnectionResponse,
    GoogleDriveFolderItem,
    GoogleDriveStatusResponse,
    IntegrationSyncLogResponse,
    OAuthCallbackRequest,
    OAuthUrlResponse,
    ProjectDriveOverviewResponse,
)
from app.services.audit_service import AuditService
from app.services.document_pipeline_service import SUPPORTED_EXTENSIONS, DocumentPipelineService
from app.services.google_drive_client import GoogleDriveAPIError, GoogleDriveClient
from app.services.integration_common import (
    create_oauth_state_token,
    list_sync_logs,
    record_sync_log,
    verify_oauth_state_token,
)


def _parse_google_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class GoogleDriveIntegrationService:
    """Manages Google Drive OAuth, folder discovery/mapping, and document ingestion sync."""

    def __init__(
        self,
        db: Session,
        client: GoogleDriveClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.client = client or GoogleDriveClient(self.settings)
        self.pipeline = DocumentPipelineService(db, self.settings)
        self.audit = AuditService(db)

    def _get_valid_token(self, conn: GoogleDriveConnection) -> str:
        token = decrypt_secret(conn.access_token_enc)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google Drive access token missing; reconnect Google Drive.",
            )
        now = utcnow()
        expires_at = ensure_utc(conn.token_expires_at)
        if expires_at and expires_at - timedelta(minutes=2) <= now:
            refresh_tok = decrypt_secret(conn.refresh_token_enc)
            if not refresh_tok:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Google Drive token expired and no refresh token is available.",
                )
            refreshed = self.client.refresh_access_token(refresh_tok)
            token = refreshed["access_token"]
            conn.access_token_enc = encrypt_secret(token)
            conn.token_expires_at = now + timedelta(seconds=int(refreshed.get("expires_in", 3600)))
            self.db.flush()
        return token

    def get_status(self, organization_id: UUID) -> GoogleDriveStatusResponse:
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        mapped_count = int(
            self.db.scalar(
                select(func.count(DriveFolderMapping.id)).where(
                    DriveFolderMapping.organization_id == organization_id
                )
            )
            or 0
        )
        doc_count = int(
            self.db.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == organization_id,
                    Document.source_type == "GOOGLE_DRIVE",
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db, organization_id=organization_id, provider="GOOGLE_DRIVE", limit=10
        )
        return GoogleDriveStatusResponse(
            configured=self.settings.is_google_drive_configured,
            connected=bool(conn and conn.status == "ACTIVE"),
            connection=(
                GoogleDriveConnectionResponse.model_validate(conn) if conn else None
            ),
            mapped_folder_count=mapped_count,
            document_count=doc_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def generate_oauth_url(self, organization_id: UUID, user_id: UUID) -> OAuthUrlResponse:
        state = create_oauth_state_token(
            purpose="google_drive_oauth_state",
            organization_id=organization_id,
            user_id=user_id,
            settings=self.settings,
        )
        try:
            url = self.client.build_authorize_url(state)
        except GoogleDriveAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        return OAuthUrlResponse(auth_url=url, state=state, expires_in_minutes=15)

    def handle_oauth_callback(
        self, *, organization_id: UUID, user_id: UUID, payload: OAuthCallbackRequest
    ) -> GoogleDriveConnectionResponse:
        state_org_id, state_user_id = verify_oauth_state_token(
            payload.state, expected_purpose="google_drive_oauth_state", settings=self.settings
        )
        if state_org_id != organization_id or state_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Google Drive OAuth state does not match active user or organization.",
            )

        try:
            token_data = self.client.exchange_code(payload.code)
            access_token = token_data["access_token"]
            email = self.client.get_user_email(access_token)
        except GoogleDriveAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        now = utcnow()
        expires_at = now + timedelta(seconds=int(token_data.get("expires_in", 3600)))
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        if conn is None:
            conn = GoogleDriveConnection(
                organization_id=organization_id,
                google_account_email=email,
                access_token_enc=encrypt_secret(access_token),
                refresh_token_enc=encrypt_secret(token_data.get("refresh_token")),
                token_expires_at=expires_at,
                scopes=token_data.get("scope"),
                status="ACTIVE",
                connected_by_user_id=user_id,
                connected_at=now,
            )
            self.db.add(conn)
        else:
            conn.google_account_email = email
            conn.access_token_enc = encrypt_secret(access_token)
            if token_data.get("refresh_token"):
                conn.refresh_token_enc = encrypt_secret(token_data.get("refresh_token"))
            conn.token_expires_at = expires_at
            conn.scopes = token_data.get("scope") or conn.scopes
            conn.status = "ACTIVE"
            conn.last_error = None

        self.db.flush()
        self.audit.record_event(
            action="google_drive.connected",
            entity_type="google_drive_connection",
            entity_id=conn.id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"email": email},
        )
        self.db.commit()
        self.db.refresh(conn)
        return GoogleDriveConnectionResponse.model_validate(conn)

    def disconnect(self, organization_id: UUID, user_id: UUID) -> None:
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No Google Drive connection exists for this organization.",
            )
        conn_id = conn.id
        email = conn.google_account_email
        self.db.delete(conn)
        self.audit.record_event(
            action="google_drive.disconnected",
            entity_type="google_drive_connection",
            entity_id=conn_id,
            organization_id=organization_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"email": email},
        )
        self.db.commit()

    def list_folders(self, organization_id: UUID) -> list[GoogleDriveFolderItem]:
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Google Drive is not connected for this organization.",
            )
        try:
            token = self._get_valid_token(conn)
            folders = self.client.list_folders(token)
        except GoogleDriveAPIError as exc:
            conn.last_error = exc.message
            self.db.commit()
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        return [
            GoogleDriveFolderItem(
                id=str(f["id"]),
                name=str(f.get("name") or f["id"]),
                modified_time=_parse_google_dt(f.get("modifiedTime")),
                web_view_link=f.get("webViewLink"),
            )
            for f in folders
        ]

    def get_project_overview(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectDriveOverviewResponse:
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        mappings = list(
            self.db.scalars(
                select(DriveFolderMapping)
                .where(
                    DriveFolderMapping.organization_id == organization_id,
                    DriveFolderMapping.project_id == project_id,
                )
                .order_by(DriveFolderMapping.folder_name.asc())
            ).all()
        )
        doc_count = int(
            self.db.scalar(
                select(func.count(Document.id)).where(
                    Document.organization_id == organization_id,
                    Document.project_id == project_id,
                    Document.source_type == "GOOGLE_DRIVE",
                )
            )
            or 0
        )
        logs = list_sync_logs(
            self.db,
            organization_id=organization_id,
            project_id=project_id,
            provider="GOOGLE_DRIVE",
            limit=10,
        )
        return ProjectDriveOverviewResponse(
            connected=bool(conn and conn.status == "ACTIVE"),
            connection=(
                GoogleDriveConnectionResponse.model_validate(conn) if conn else None
            ),
            mappings=[DriveFolderMappingResponse.model_validate(m) for m in mappings],
            document_count=doc_count,
            recent_sync_logs=[IntegrationSyncLogResponse.model_validate(l) for l in logs],
        )

    def map_folder(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        payload: DriveFolderMappingCreateRequest,
    ) -> tuple[DriveFolderMappingResponse, DriveSyncResult | None]:
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        if conn is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Connect Google Drive before mapping folders.",
            )

        existing = self.db.scalar(
            select(DriveFolderMapping).where(
                DriveFolderMapping.project_id == project_id,
                DriveFolderMapping.google_drive_connection_id == conn.id,
                DriveFolderMapping.drive_folder_id == payload.drive_folder_id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This Google Drive folder is already mapped to this project.",
            )

        mapping = DriveFolderMapping(
            organization_id=organization_id,
            project_id=project_id,
            google_drive_connection_id=conn.id,
            drive_folder_id=payload.drive_folder_id.strip(),
            folder_name=payload.folder_name.strip(),
            sync_enabled=True,
            last_sync_status="NEVER_SYNCED",
        )
        self.db.add(mapping)
        self.db.flush()

        self.audit.record_event(
            action="google_drive.folder_mapped",
            entity_type="drive_folder_mapping",
            entity_id=mapping.id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"folder_name": mapping.folder_name},
        )

        sync_result: DriveSyncResult | None = None
        if payload.trigger_initial_sync and conn.status == "ACTIVE":
            sync_result = self._sync_single_mapping(conn, mapping, user_id=user_id)

        self.db.commit()
        self.db.refresh(mapping)
        return DriveFolderMappingResponse.model_validate(mapping), sync_result

    def unmap_folder(
        self, organization_id: UUID, project_id: UUID, mapping_id: UUID, user_id: UUID
    ) -> None:
        mapping = self.db.scalar(
            select(DriveFolderMapping).where(
                DriveFolderMapping.id == mapping_id,
                DriveFolderMapping.organization_id == organization_id,
                DriveFolderMapping.project_id == project_id,
            )
        )
        if mapping is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Drive folder mapping not found.",
            )
        folder_name = mapping.folder_name
        self.db.delete(mapping)
        self.audit.record_event(
            action="google_drive.folder_unmapped",
            entity_type="drive_folder_mapping",
            entity_id=mapping_id,
            organization_id=organization_id,
            project_id=project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"folder_name": folder_name},
        )
        self.db.commit()

    def _sync_single_mapping(
        self, conn: GoogleDriveConnection, mapping: DriveFolderMapping, *, user_id: UUID | None
    ) -> DriveSyncResult:
        now = utcnow()
        mapping.last_sync_status = "SYNCING"
        self.db.flush()

        discovered = 0
        processed = 0
        skipped = 0
        failed = 0

        try:
            token = self._get_valid_token(conn)
            files = self.client.list_folder_files(token, mapping.drive_folder_id)
            discovered = len(files)

            for f in files:
                mime = f.get("mimeType")
                orig_name = str(f.get("name") or f["id"])
                is_google_native = mime in self.client.EXPORT_MIME_MAP
                ext = Path(orig_name).suffix.lower()
                if not is_google_native and ext not in SUPPORTED_EXTENSIONS:
                    continue
                try:
                    raw_bytes, dl_name, dl_mime = self.client.download_file_bytes(
                        token, str(f["id"]), mime, orig_name
                    )
                    doc, was_skipped = self.pipeline.ingest_bytes(
                        organization_id=mapping.organization_id,
                        project_id=mapping.project_id,
                        user_id=user_id,
                        filename=dl_name,
                        raw_bytes=raw_bytes,
                        title=Path(orig_name).stem,
                        source_type="GOOGLE_DRIVE",
                        mime_type=dl_mime,
                        external_file_id=str(f["id"]),
                        external_url=f.get("webViewLink"),
                        drive_folder_mapping_id=mapping.id,
                        external_modified_at=_parse_google_dt(f.get("modifiedTime")),
                    )
                    if doc.processing_status == "FAILED":
                        failed += 1
                    elif was_skipped:
                        skipped += 1
                    else:
                        processed += 1
                except Exception:
                    failed += 1

            mapping.last_synced_at = now
            mapping.last_sync_status = "SUCCESS" if failed == 0 else "PARTIAL"
            mapping.last_sync_error = (
                f"{failed} file(s) failed document processing." if failed > 0 else None
            )
            conn.last_synced_at = now
            conn.last_sync_status = mapping.last_sync_status
            conn.last_error = mapping.last_sync_error

            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="GOOGLE_DRIVE",
                sync_mode="MANUAL",
                status_val=mapping.last_sync_status,
                items_synced=processed,
                details={
                    "folder_name": mapping.folder_name,
                    "discovered": discovered,
                    "processed": processed,
                    "skipped": skipped,
                    "failed": failed,
                },
                triggered_by_user_id=user_id,
            )
            return DriveSyncResult(
                mapping_id=mapping.id,
                folder_name=mapping.folder_name,
                status=mapping.last_sync_status,
                files_discovered=discovered,
                files_processed=processed,
                files_skipped_unchanged=skipped,
                files_failed=failed,
                synced_at=now,
            )
        except Exception as exc:
            err = str(exc)
            mapping.last_synced_at = now
            mapping.last_sync_status = "FAILED"
            mapping.last_sync_error = err[:1000]
            conn.last_sync_status = "FAILED"
            conn.last_error = err[:1000]
            record_sync_log(
                self.db,
                organization_id=mapping.organization_id,
                project_id=mapping.project_id,
                provider="GOOGLE_DRIVE",
                sync_mode="MANUAL",
                status_val="FAILED",
                items_synced=0,
                error_message=err[:1000],
                triggered_by_user_id=user_id,
            )
            return DriveSyncResult(
                mapping_id=mapping.id,
                folder_name=mapping.folder_name,
                status="FAILED",
                files_discovered=discovered,
                files_processed=processed,
                files_skipped_unchanged=skipped,
                files_failed=failed,
                error=err,
                synced_at=now,
            )

    def sync_project(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        user_id: UUID,
        mapping_id: UUID | None = None,
    ) -> list[DriveSyncResult]:
        stmt = select(DriveFolderMapping).where(
            DriveFolderMapping.organization_id == organization_id,
            DriveFolderMapping.project_id == project_id,
        )
        if mapping_id is not None:
            stmt = stmt.where(DriveFolderMapping.id == mapping_id)
        mappings = list(self.db.scalars(stmt).all())
        if not mappings:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No mapped Google Drive folders found for this project.",
            )
        conn = self.db.scalar(
            select(GoogleDriveConnection).where(
                GoogleDriveConnection.organization_id == organization_id
            )
        )
        if conn is None or conn.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Active Google Drive connection is required.",
            )
        results = [self._sync_single_mapping(conn, m, user_id=user_id) for m in mappings]
        self.db.commit()
        return results

