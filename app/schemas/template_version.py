from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.models import TemplateVersionStatus


class TemplateVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    version: int
    status: TemplateVersionStatus
    variables: list[str]
    created_at: datetime
    published_at: datetime | None
