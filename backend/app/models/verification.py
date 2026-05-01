from __future__ import annotations

from ..infra.db import db
from .base import TimestampMixin


class SmsVerificationCode(db.Model, TimestampMixin):
    __tablename__ = "sms_verification_codes"

    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(32), nullable=False, index=True)
    code = db.Column(db.String(12), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)
