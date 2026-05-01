from typing import Optional

from ...infra.db import db
from ...models import RecognitionSession
from .schemas import RecognitionResult


class RecognitionRepository:
    def create_session(self, result: RecognitionResult) -> RecognitionSession:
        session = RecognitionSession(
            token=result.token,
            predicted_label=result.predicted_label,
            confidence=result.confidence,
            temp_image_path=result.temp_image_path,
            original_filename=result.original_filename,
            mime_type=result.mime_type,
            size_bytes=result.size_bytes,
        )
        db.session.add(session)
        db.session.commit()
        return session

    def get_by_token(self, token: str) -> Optional[RecognitionSession]:
        return RecognitionSession.query.filter_by(token=token).first()

    def save(self, session: RecognitionSession) -> RecognitionSession:
        db.session.add(session)
        db.session.commit()
        return session

    def paginate(self, page: int, per_page: int):
        return RecognitionSession.query.order_by(RecognitionSession.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    def get_by_id(self, record_id: int) -> Optional[RecognitionSession]:
        return RecognitionSession.query.get(record_id)

    def delete(self, session: RecognitionSession) -> None:
        db.session.delete(session)
        db.session.commit()
