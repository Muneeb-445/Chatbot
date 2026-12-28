"""Assistant status response."""

from typing import Literal

from pydantic import BaseModel


class AssistantStatusOut(BaseModel):
    # mock: the offline test mode, which needs no provider
    status: Literal["connected", "not_connected", "mock"]
