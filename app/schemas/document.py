from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentGenerateRequest(BaseModel):
    template_code: str = Field(min_length=1, max_length=100)
    version: int | None = Field(default=None, ge=1)
    variables: dict[str, str]


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_version_id: int
    version: int
    download_url: str
    created_at: datetime
