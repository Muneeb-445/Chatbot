"""Health check response."""

from typing import Literal

from pydantic import BaseModel


class HealthOut(BaseModel):
    status: Literal["ok", "degraded", "down"]
    llm_mode: str
    database: Literal["ok", "down"]
    redis: Literal["ok", "down"]
