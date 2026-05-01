from ..infra.db import db
from .base import TimestampMixin


class RecognitionSession(db.Model, TimestampMixin):
    __tablename__ = "recognition_sessions"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    predicted_label = db.Column(db.String(64), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    temp_image_path = db.Column(db.String(512), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(128), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
    is_promoted = db.Column(db.Boolean, nullable=False, default=False)
    user_name = db.Column(db.String(50), nullable=True)
    phone = db.Column(db.String(32), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="success")
    device = db.Column(db.String(100), nullable=True)
    ip_address = db.Column(db.String(50), nullable=True)
    account_id = db.Column(db.Integer, nullable=True)
    has_layout_selection = db.Column(db.Boolean, nullable=False, default=False)
    layout_selection_id = db.Column(db.Integer, nullable=True)
    remark = db.Column(db.Text, nullable=True)


class ImageAsset(db.Model, TimestampMixin):
    __tablename__ = "image_assets"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False, index=True)
    recognition_session_id = db.Column(
        db.Integer,
        db.ForeignKey("recognition_sessions.id"),
        nullable=False,
        unique=True,
    )
    file_path = db.Column(db.String(512), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(128), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False)
