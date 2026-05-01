from __future__ import annotations

import hashlib

from ..infra.db import db
from .base import TimestampMixin


class User(db.Model, TimestampMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)
    phone = db.Column(db.String(32), unique=True, nullable=False)
    email = db.Column(db.String(100), nullable=True)
    real_name = db.Column(db.String(50), nullable=True)
    role = db.Column(db.String(20), nullable=False, default="user")
    avatar = db.Column(db.String(255), nullable=True)
    status = db.Column(db.Integer, nullable=False, default=1)
    last_login = db.Column(db.DateTime, nullable=True)

    def set_password(self, password: str) -> None:
        salted = password + "gagaxin_salt"
        self.password = hashlib.sha256(salted.encode()).hexdigest()

    def check_password(self, password: str) -> bool:
        salted = password + "gagaxin_salt"
        return hashlib.sha256(salted.encode()).hexdigest() == self.password
