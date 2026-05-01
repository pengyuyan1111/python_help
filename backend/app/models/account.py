from ..infra.db import db
from .base import TimestampMixin


class Account(db.Model, TimestampMixin):
    __tablename__ = "accounts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=True)
    phone = db.Column(db.String(32), nullable=False)
    address_province = db.Column(db.String(50), nullable=True)
    address_city = db.Column(db.String(50), nullable=True)
    address_district = db.Column(db.String(50), nullable=True)
    address_detail = db.Column(db.String(255), nullable=True)
    room_type = db.Column(db.String(50), nullable=True)
    room_area = db.Column(db.Float, nullable=True)
    room_length = db.Column(db.Float, nullable=True)
    room_width = db.Column(db.Float, nullable=True)
    room_height = db.Column(db.Float, nullable=True)
    room_photos = db.Column(db.Text, nullable=True)
    room_requirements = db.Column(db.Text, nullable=True)
    service_type = db.Column(db.String(50), nullable=True)
    service_need = db.Column(db.Text, nullable=True)
    elderly_info = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending")
    remark = db.Column(db.Text, nullable=True)
