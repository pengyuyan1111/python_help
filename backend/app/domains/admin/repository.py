from __future__ import annotations

from ...infra.db import db
from ...models import RecognitionSession


class AdminRepository:
    def recognition_count(self) -> int:
        return RecognitionSession.query.count()

    def recognition_success_count(self) -> int:
        return RecognitionSession.query.filter(RecognitionSession.confidence > 0.80).count()

    def recognition_pending_count(self) -> int:
        return RecognitionSession.query.filter_by(is_promoted=False).count()

    def recognition_statistics(self) -> dict:
        rows = (
            db.session.query(
                RecognitionSession.predicted_label,
                db.func.count(RecognitionSession.id),
            )
            .group_by(RecognitionSession.predicted_label)
            .all()
        )
        return {label: count for label, count in rows}
