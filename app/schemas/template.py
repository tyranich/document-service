from pydantic import BaseModel, ConfigDict, Field


class TemplateCreate(BaseModel):
    code: str = Field(max_length=100)
    name: str = Field(max_length=255)


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str