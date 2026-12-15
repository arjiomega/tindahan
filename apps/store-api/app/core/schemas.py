# app/core/schemas.py
from enum import StrEnum

from pydantic import BaseModel


class HealthStatus(StrEnum):
    OK = "ok"
    ERROR = "error"


class HealthResponse(BaseModel):
    status: HealthStatus


class DatabaseHealthResponse(BaseModel):
    status: HealthStatus
    database: HealthStatus


class PaginationMeta(BaseModel):
    total: int
    page: int
    per_page: int
    total_pages: int


class PaginationLinks(BaseModel):
    self: str
    first: str
    last: str
    prev: str | None
    next: str | None
