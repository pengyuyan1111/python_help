from __future__ import annotations

from typing import Optional

from ...infra.db import db
from ...models import LayoutSelection


class LayoutRepository:
    def create(self, payload: dict) -> LayoutSelection:
        layout = LayoutSelection(**payload)
        db.session.add(layout)
        db.session.commit()
        return layout

    def get(self, layout_id: int) -> Optional[LayoutSelection]:
        return LayoutSelection.query.get(layout_id)

    def save(self, layout: LayoutSelection) -> LayoutSelection:
        db.session.add(layout)
        db.session.commit()
        return layout

    def by_user(self, user_id: Optional[int]):
        query = LayoutSelection.query
        if user_id is not None:
            query = query.filter_by(user_id=user_id)
        return query.order_by(LayoutSelection.created_at.desc()).all()
