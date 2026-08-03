import html
import re
import shutil
import zipfile
from pathlib import Path

from fastapi import UploadFile

from app.config import settings


class FileService:
    VARIABLE_PATTERN = re.compile(r"{{\s*([a-zA-Z_][\w]*(?:\.[a-zA-Z_][\w]*)*)\s*}}")

    @classmethod
    def templates_dir(cls) -> Path:
        path = settings.storage_dir / "templates"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @classmethod
    def documents_dir(cls) -> Path:
        path = settings.storage_dir / "documents"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @classmethod
    def save_template(cls, template_id: int, version: int, file: UploadFile) -> str:
        path = cls.templates_dir() / f"template_{template_id}_v{version}.docx"
        with path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        return str(path)

    @classmethod
    def extract_variables(cls, file_path: str) -> list[str]:
        """Extract only simple {{ dotted.variable }} placeholders from DOCX XML."""
        with zipfile.ZipFile(file_path) as document:
            xml_parts = (
                document.read(name).decode("utf-8")
                for name in document.namelist()
                if name.startswith("word/") and name.endswith(".xml")
            )
            variables = {
                variable
                for xml in xml_parts
                for variable in cls.VARIABLE_PATTERN.findall(
                    html.unescape(re.sub(r"<[^>]+>", "", xml))
                )
            }
        return sorted(variables)
