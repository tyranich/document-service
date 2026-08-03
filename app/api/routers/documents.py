from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.config import settings
from app.models.models import Document
from app.schemas.document import DocumentGenerateRequest, DocumentResponse
from app.services.template import TemplateService

router = APIRouter(prefix="/documents", tags=["documents"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def document_response(document: Document) -> DocumentResponse:
    download_path = f"/documents/{document.id}/download"
    return DocumentResponse(
        id=document.id,
        template_version_id=document.template_version_id,
        version=document.template_version.version,
        download_url=f"{settings.public_base_url.rstrip('/')}{download_path}",
        created_at=document.created_at,
    )


@router.post("", response_model=DocumentResponse, status_code=201)
def generate_document(data: DocumentGenerateRequest, db: Session = Depends(get_db)):
    document = TemplateService(db).generate_document(data)
    return document_response(document)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: int, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document_response(document)


@router.get(
    "/{document_id}/download",
    name="download_document",
    response_class=FileResponse,
    summary="Download generated PDF",
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_document(document_id: int, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not Path(document.pdf_path).is_file():
        raise HTTPException(status_code=404, detail="PDF file not found.")
    return FileResponse(document.pdf_path, media_type="application/pdf", filename=f"document_{document.id}.pdf")
