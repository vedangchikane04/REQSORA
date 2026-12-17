from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID | None
    project_id: UUID | None
    actor_type: str
    actor_id: UUID | None
    actor_name: str | None = None
    action: str
    entity_type: str
    entity_id: UUID | None
    metadata: dict[str, Any] | None = None
    created_at: datetime
