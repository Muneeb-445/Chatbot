"""Document response shape."""

from datetime import datetime

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: int
    filename: str
    file_size: int
    status: str
    error_message: str = ""
    page_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}
