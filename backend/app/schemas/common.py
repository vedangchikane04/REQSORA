from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class MessageResponse(BaseModel):
    message: str


class OrmBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TimestampedSchema(OrmBaseModel):
    id: UUID
    created_at: datetime
    updated_at: datetime
