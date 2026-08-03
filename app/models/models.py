from datetime import datetime
from enum import Enum

from sqlalchemy import (
    JSON,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Template(Base):
    __tablename__ = "templates"

    id: Mapped[int] = mapped_column(primary_key=True)

    code: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    versions: Mapped[list["TemplateVersion"]] = relationship(
        back_populates="template",
        order_by="TemplateVersion.version"
    )


class TemplateVersionStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class TemplateVersion(Base):
    __tablename__ = "template_versions"

    __table_args__ = (
        UniqueConstraint(
            "template_id",
            "version",
            name="uq_template_version",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    template_id: Mapped[int] = mapped_column(
        ForeignKey("templates.id"),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        nullable=False,
    )

    status: Mapped[TemplateVersionStatus] = mapped_column(
        SqlEnum(TemplateVersionStatus),
        nullable=False,
        default=TemplateVersionStatus.DRAFT,
    )

    docx_path: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    variables: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    template: Mapped["Template"] = relationship(
        back_populates="versions",
    )

    documents: Mapped[list["Document"]] = relationship(
        back_populates="template_version",
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)

    template_version_id: Mapped[int] = mapped_column(
        ForeignKey("template_versions.id"),
        nullable=False,
    )

    variables: Mapped[dict[str, str]] = mapped_column(
        JSON,
        nullable=False,
    )

    pdf_path: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    template_version: Mapped["TemplateVersion"] = relationship(
        back_populates="documents",
    )
