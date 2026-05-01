from __future__ import annotations

from typing import Optional

from werkzeug.datastructures import FileStorage
from PIL import Image as PILImage

from ...common.errors import NotFoundError, ValidationError
from ...infra.storage import save_temp_image
from .repository import RecognitionRepository
from .schemas import RecognitionResult


class RecognitionService:
    def __init__(self, repository: Optional[RecognitionRepository] = None):
        self.repository = repository or RecognitionRepository()

    def recognize(self, image: FileStorage) -> RecognitionResult:
        if image is None:
            raise ValidationError("image is required")

        stored = save_temp_image(image)
        with PILImage.open(stored.path).convert("RGB") as pil_image:
            if pil_image.size[0] < 224 or pil_image.size[1] < 224:
                raise ValidationError("image is too small for recognition")
            from ...infra.ml.predictor import get_predictor
            predicted_label, confidence = get_predictor().predict(pil_image)

        result = RecognitionResult(
            token=stored.token,
            predicted_label=predicted_label,
            confidence=confidence,
            temp_image_path=stored.path,
            original_filename=stored.original_name,
            mime_type=stored.mime_type,
            size_bytes=stored.size_bytes,
        )
        self.repository.create_session(result)
        return result

    def get_session(self, token: str):
        session = self.repository.get_by_token(token)
        if session is None:
            raise NotFoundError("recognition session not found")
        return session

    def list_records(self, page: int, per_page: int) -> dict:
        pagination = self.repository.paginate(page, per_page)
        return {
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "records": [self._record_to_dict(item) for item in pagination.items],
        }

    def get_record(self, record_id: int) -> dict:
        record = self.repository.get_by_id(record_id)
        if record is None:
            raise NotFoundError("recognition record not found")
        return self._record_to_dict(record)

    def delete_record(self, record_id: int) -> None:
        record = self.repository.get_by_id(record_id)
        if record is None:
            raise NotFoundError("recognition record not found")
        self.repository.delete(record)

    def batch_delete(self, record_ids: list[int]) -> int:
        deleted = 0
        for record_id in record_ids:
            record = self.repository.get_by_id(record_id)
            if record is not None:
                self.repository.delete(record)
                deleted += 1
        return deleted

    def _record_to_dict(self, record) -> dict:
        image_url = f"/api/v1/recognitions/{record.token}/image" if record.token else record.temp_image_path
        return {
            "id": record.id,
            "token": record.token,
            "user_info": {
                "user_name": record.user_name,
                "phone": record.phone,
            },
            "recognition_info": {
                "category": record.predicted_label,
                "confidence": record.confidence,
                "image_path": image_url,
                "status": record.status,
            },
            "device_info": {
                "device": record.device,
                "ip_address": record.ip_address,
            },
            "related_info": {
                "account_id": record.account_id,
                "has_layout_selection": record.has_layout_selection,
                "layout_selection_id": record.layout_selection_id,
                "remark": record.remark,
            },
            "time_info": {
                "create_time": record.created_at.strftime("%Y-%m-%d %H:%M:%S") if record.created_at else None,
                "update_time": record.updated_at.strftime("%Y-%m-%d %H:%M:%S") if record.updated_at else None,
            },
        }
