from __future__ import annotations

from typing import Optional

from ...common.errors import NotFoundError
from .repository import LayoutRepository


class LayoutService:
    def __init__(self, repository: Optional[LayoutRepository] = None):
        self.repository = repository or LayoutRepository()

    def create(self, payload: dict) -> dict:
        layout = self.repository.create(payload)
        return self._to_dict(layout)

    def get(self, layout_id: int) -> dict:
        layout = self.repository.get(layout_id)
        if layout is None:
            raise NotFoundError("layout not found")
        return self._to_dict(layout)

    def update(self, layout_id: int, payload: dict) -> dict:
        layout = self.repository.get(layout_id)
        if layout is None:
            raise NotFoundError("layout not found")
        for key, value in payload.items():
            if hasattr(layout, key):
                setattr(layout, key, value)
        self.repository.save(layout)
        return self._to_dict(layout)

    def convert_to_order(self, layout_id: int) -> dict:
        layout = self.repository.get(layout_id)
        if layout is None:
            raise NotFoundError("layout not found")
        layout.is_converted = True
        self.repository.save(layout)
        return self._to_dict(layout)

    def by_user(self, user_id: Optional[int]) -> list[dict]:
        return [self._to_dict(item) for item in self.repository.by_user(user_id)]

    def _to_dict(self, layout) -> dict:
        return {
            "id": layout.id,
            "recognition_type": layout.recognition_type,
            "recognition_confidence": layout.recognition_confidence,
            "original_image_path": layout.original_image_path,
            "layout_type": layout.layout_type,
            "layout_style": layout.layout_style,
            "layout_color": layout.layout_color,
            "room_length": layout.room_length,
            "room_width": layout.room_width,
            "room_height": layout.room_height,
            "room_area": layout.room_area,
            "special_requirements": layout.special_requirements,
            "budget": layout.budget,
            "preferred_materials": layout.preferred_materials,
            "is_converted": layout.is_converted,
            "related_order_id": layout.related_order_id,
            "order_id": layout.order_id,
            "related_account_id": layout.related_account_id,
            "user_id": layout.user_id,
            "recognition_record_id": layout.recognition_record_id,
        }
