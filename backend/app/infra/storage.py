from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from ..common.errors import ValidationError


ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}


@dataclass
class StoredFile:
    token: str
    path: str
    original_name: str
    mime_type: str
    size_bytes: int


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _build_filename(original_name: str) -> tuple[str, str]:
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError("unsupported image type")
    token = uuid4().hex
    return token, f"{token}{extension}"


def save_temp_image(file: FileStorage) -> StoredFile:
    token, filename = _build_filename(file.filename or "upload.jpg")
    date_prefix = datetime.utcnow().strftime("%Y/%m/%d")
    target = Path(current_app.config["TEMP_UPLOAD_DIR"]) / date_prefix / filename
    _ensure_parent(target)
    file.save(target)

    return StoredFile(
        token=token,
        path=str(target),
        original_name=secure_filename(file.filename or filename),
        mime_type=file.mimetype or "application/octet-stream",
        size_bytes=target.stat().st_size,
    )


def promote_temp_image(temp_path: str, order_id: int, original_name: str) -> str:
    source = Path(temp_path)
    if not source.exists():
        raise ValidationError("temp image does not exist", code="TEMP_FILE_MISSING")

    extension = source.suffix.lower()
    final_name = f"{uuid4().hex}{extension}"
    target = Path(current_app.config["FINAL_UPLOAD_DIR"]) / str(order_id) / final_name
    _ensure_parent(target)
    shutil.move(str(source), str(target))
    return str(target)


def remove_file_if_exists(path: Optional[str]) -> None:
    if not path:
        return
    file_path = Path(path)
    if file_path.exists() and file_path.is_file():
        os.remove(file_path)
