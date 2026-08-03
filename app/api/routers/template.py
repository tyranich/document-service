from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    File,
    UploadFile,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import verify_admin
from app.db.database import SessionLocal
from app.exceptions import (
    TemplateAlreadyExistsError,
    TemplateNotFoundError,
    TemplateVersionNotFoundError,
)
from app.models.models import TemplateVersion
from app.schemas.template import TemplateCreate, TemplateResponse
from app.schemas.template_version import TemplateVersionResponse
from app.services.template import TemplateService

router = APIRouter(
    prefix="/templates",
    tags=["Templates"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post(
    "",
    response_model=TemplateResponse,
    status_code=201,
)
def create_template(
    data: TemplateCreate,
    db: Session = Depends(get_db),
    admin: str = Depends(verify_admin),
):
    service = TemplateService(db)

    try:
        template = service.create_template(data)
    except TemplateAlreadyExistsError as e:
        raise HTTPException(
            status_code=409,
            detail=str(e),
        )

    return TemplateResponse.model_validate(template)


@router.post(
    "/{template_id}/versions",
    response_model=TemplateVersionResponse,
    status_code=201,
)
def create_version(
    template_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: str = Depends(verify_admin),
):
    service = TemplateService(db)

    try:
        version = service.create_version(
            template_id=template_id,
            file=file,
        )
    except TemplateNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    return TemplateVersionResponse.model_validate(version)


@router.post(
    "/versions/{version_id}/publish",
    response_model=TemplateVersionResponse,
)
def publish_version(
    version_id: int,
    db: Session = Depends(get_db),
    admin: str = Depends(verify_admin),
):
    service = TemplateService(db)

    try:
        version = service.publish_version(version_id)
    except TemplateVersionNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )

    return TemplateVersionResponse.model_validate(version)


@router.get(
    "/{template_id}/versions",
    response_model=list[TemplateVersionResponse],
)
def get_template_versions(
    template_id: int,
    db: Session = Depends(get_db),
    admin: str = Depends(verify_admin),
):
    service = TemplateService(db)

    return service.get_template_versions(template_id)


@router.get("/versions/{version_id}/download")
def download_template_version(
    version_id: int,
    db: Session = Depends(get_db),
    admin: str = Depends(verify_admin),
):
    template_version = db.get(TemplateVersion, version_id)

    if template_version is None:
        raise HTTPException(
            status_code=404,
            detail="Template version not found.",
        )

    return FileResponse(
        path=template_version.docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"template_v{template_version.version}.docx",
    )
