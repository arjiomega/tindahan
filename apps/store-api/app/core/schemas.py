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
