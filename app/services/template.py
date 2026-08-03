import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

from docxtpl import DocxTemplate
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.exceptions import (
    TemplateAlreadyExistsError,
    TemplateNotFoundError,
    TemplateVersionNotFoundError,
)
from app.models.models import Document, Template, TemplateVersion, TemplateVersionStatus
from app.schemas.document import DocumentGenerateRequest
from app.schemas.template import TemplateCreate
from app.services.file_service import FileService


class TemplateService:
    def __init__(self, session: Session):
        self.session = session

    def create_template(self, data: TemplateCreate) -> Template:
        existing = self.session.scalar(select(Template).where(Template.code == data.code))
        if existing is not None:
            raise TemplateAlreadyExistsError(data.code)
        template = Template(code=data.code, name=data.name)
        self.session.add(template)
        self.session.commit()
        self.session.refresh(template)
        return template

    def create_version(self, template_id: int, file: UploadFile) -> TemplateVersion:
        if not file.filename or not file.filename.lower().endswith(".docx"):
            raise HTTPException(status_code=422, detail="Only .docx template files are supported.")
        template = self.session.get(Template, template_id)
        if template is None:
            raise TemplateNotFoundError(template_id)
        last_version = self.session.scalar(
            select(func.max(TemplateVersion.version)).where(TemplateVersion.template_id == template_id)
        )
        version_number = 1 if last_version is None else last_version + 1
        path = FileService.save_template(template_id, version_number, file)
        try:
            variables = FileService.extract_variables(path)
        except Exception as error:
            Path(path).unlink(missing_ok=True)
            raise HTTPException(status_code=422, detail="The uploaded file is not a valid DOCX template.") from error
        version = TemplateVersion(
            template_id=template_id,
            version=version_number,
            status=TemplateVersionStatus.DRAFT,
            docx_path=path,
            variables=variables,
        )
        self.session.add(version)
        self.session.commit()
        self.session.refresh(version)
        return version

    def publish_version(self, version_id: int) -> TemplateVersion:
        template_version = self.session.get(TemplateVersion, version_id)
        if template_version is None:
            raise TemplateVersionNotFoundError(version_id)
        if template_version.status == TemplateVersionStatus.ARCHIVED:
            raise HTTPException(status_code=409, detail="Archived versions cannot be published again.")
        for old_version in self.session.scalars(
            select(TemplateVersion).where(
                TemplateVersion.template_id == template_version.template_id,
                TemplateVersion.status == TemplateVersionStatus.PUBLISHED,
                TemplateVersion.id != template_version.id,
            )
        ):
            old_version.status = TemplateVersionStatus.ARCHIVED
        # Flush archival updates first so PostgreSQL's partial unique index is
        # satisfied even when the new version has a lower database id.
        self.session.flush()
        template_version.status = TemplateVersionStatus.PUBLISHED
        template_version.published_at = datetime.now(UTC)
        self.session.commit()
        self.session.refresh(template_version)
        return template_version

    def get_template_versions(self, template_id: int) -> list[TemplateVersion]:
        if self.session.get(Template, template_id) is None:
            raise TemplateNotFoundError(template_id)
        return list(
            self.session.scalars(
                select(TemplateVersion)
                .where(TemplateVersion.template_id == template_id)
                .order_by(TemplateVersion.version)
            )
        )

    @staticmethod
    def _render_context(values: dict[str, str]) -> dict[str, object]:
        context: dict[str, object] = {}
        for name, value in values.items():
            target = context
            parts = name.split(".")
            for part in parts[:-1]:
                child = target.setdefault(part, {})
                if not isinstance(child, dict):
                    raise HTTPException(status_code=422, detail=f"Conflicting variable name: {name}.")
                target = child
            target[parts[-1]] = value
        return context

    @staticmethod
    def _convert_to_pdf(source: Path, destination: Path) -> None:
        profile = (destination.parent / f".lo-profile-{uuid.uuid4()}").resolve()
        profile.mkdir()
        try:
            result = subprocess.run(
                [
                    "soffice",
                    "--headless",
                    f"-env:UserInstallation={profile.as_uri()}",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(destination.parent),
                    str(source),
                ],
                capture_output=True,
                text=True,
                timeout=90,
            )
            generated = destination.parent / f"{source.stem}.pdf"
            if result.returncode != 0 or not generated.exists():
                raise RuntimeError(result.stderr or "LibreOffice did not produce a PDF.")
            if generated != destination:
                generated.replace(destination)
        except FileNotFoundError as error:
            raise HTTPException(status_code=503, detail="PDF converter is unavailable.") from error
        except subprocess.TimeoutExpired as error:
            raise HTTPException(status_code=504, detail="PDF conversion timed out.") from error
        except RuntimeError as error:
            raise HTTPException(status_code=422, detail="Unable to convert this DOCX template to PDF.") from error
        finally:
            import shutil
            shutil.rmtree(profile, ignore_errors=True)

    def generate_document(self, data: DocumentGenerateRequest) -> Document:
        template = self.session.scalar(select(Template).where(Template.code == data.template_code))
        if template is None:
            raise TemplateNotFoundError(data.template_code)
        query = select(TemplateVersion).where(TemplateVersion.template_id == template.id)
        if data.version is None:
            query = query.where(TemplateVersion.status == TemplateVersionStatus.PUBLISHED)
        else:
            query = query.where(TemplateVersion.version == data.version)
        template_version = self.session.scalar(query)
        if template_version is None:
            raise HTTPException(status_code=404, detail="Requested template version was not found.")
        if template_version.status == TemplateVersionStatus.DRAFT:
            raise HTTPException(status_code=409, detail="Draft versions cannot be used for generation.")
        missing = sorted(set(template_version.variables) - set(data.variables))
        if missing:
            raise HTTPException(status_code=422, detail={"message": "Missing required variables.", "variables": missing})

        document_id = uuid.uuid4().hex
        docx_path = FileService.documents_dir() / f"{document_id}.docx"
        pdf_path = FileService.documents_dir() / f"{document_id}.pdf"
        rendered = DocxTemplate(template_version.docx_path)
        rendered.render(self._render_context(data.variables))
        rendered.save(docx_path)
        try:
            self._convert_to_pdf(docx_path, pdf_path)
        except Exception:
            docx_path.unlink(missing_ok=True)
            pdf_path.unlink(missing_ok=True)
            raise
        document = Document(template_version_id=template_version.id, variables=data.variables, pdf_path=str(pdf_path))
        self.session.add(document)
        self.session.commit()
        self.session.refresh(document)
        return document
