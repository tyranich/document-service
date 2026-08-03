from io import BytesIO
from pathlib import Path

from docx import Document as WordDocument
from fastapi import UploadFile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.database import Base
from app.models.models import TemplateVersionStatus
from app.schemas.document import DocumentGenerateRequest
from app.schemas.template import TemplateCreate
from app.services.template import TemplateService


def make_template(*variables: str) -> BytesIO:
    document = WordDocument()
    document.add_paragraph(" | ".join(f"{{{{ {variable} }}}}" for variable in variables))
    buffer = BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer


def upload(*variables: str) -> UploadFile:
    return UploadFile(filename="contract.docx", file=make_template(*variables))


def test_v1_v2_generation_and_history_are_independent(tmp_path, monkeypatch):
    settings.storage_dir = tmp_path / "storage"
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    service = TemplateService(session)

    def fake_pdf(_: object, destination):
        destination.write_bytes(b"%PDF-test")

    monkeypatch.setattr(TemplateService, "_convert_to_pdf", staticmethod(fake_pdf))

    template = service.create_template(TemplateCreate(code="contract", name="Contract"))
    v1 = service.create_version(template.id, upload("client.name", "contract.number"))
    assert v1.variables == ["client.name", "contract.number"]
    service.publish_version(v1.id)

    first = service.generate_document(
        DocumentGenerateRequest(
            template_code="contract",
            variables={"client.name": "Alice", "contract.number": "1"},
        )
    )
    first_pdf = first.pdf_path

    v2 = service.create_version(template.id, upload("client.name", "client.address", "contract.number"))
    service.publish_version(v2.id)
    session.refresh(v1)
    assert v1.status == TemplateVersionStatus.ARCHIVED
    assert [version.version for version in service.get_template_versions(template.id)] == [1, 2]

    try:
        service.generate_document(
            DocumentGenerateRequest(
                template_code="contract",
                variables={"client.name": "Bob", "contract.number": "2"},
            )
        )
    except Exception as error:
        assert getattr(error, "status_code", None) == 422
    else:
        raise AssertionError("v2 must require client.address")

    second = service.generate_document(
        DocumentGenerateRequest(
            template_code="contract",
            variables={"client.name": "Bob", "client.address": "Moscow", "contract.number": "2"},
        )
    )
    assert second.template_version_id == v2.id
    assert first_pdf != second.pdf_path
    assert Path(first_pdf).read_bytes() == b"%PDF-test"
