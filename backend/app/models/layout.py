from ..infra.db import db
from .base import TimestampMixin


class LayoutSelection(db.Model, TimestampMixin):
    __tablename__ = "layout_selections"

    id = db.Column(db.Integer, primary_key=True)
    recognition_type = db.Column(db.String(50), nullable=True)
    recognition_confidence = db.Column(db.Float, nullable=True)
    original_image_path = db.Column(db.Text, nullable=True)
    layout_type = db.Column(db.String(100), nullable=True)
    layout_style = db.Column(db.String(100), nullable=True)
    layout_color = db.Column(db.String(50), nullable=True)
    room_length = db.Column(db.Float, nullable=True)
    room_width = db.Column(db.Float, nullable=True)
    room_height = db.Column(db.Float, nullable=True)
    room_area = db.Column(db.Float, nullable=True)
    special_requirements = db.Column(db.Text, nullable=True)
    budget = db.Column(db.Float, nullable=True)
    preferred_materials = db.Column(db.String(255), nullable=True)
    is_converted = db.Column(db.Boolean, nullable=False, default=False)
    related_order_id = db.Column(db.String(50), nullable=True)
    order_id = db.Column(db.Integer, nullable=True)
    related_account_id = db.Column(db.Integer, nullable=True)
    user_id = db.Column(db.Integer, nullable=True)
    recognition_record_id = db.Column(db.Integer, nullable=True)


class LayoutSolution(db.Model, TimestampMixin):
    __tablename__ = "layout_solutions"

    id = db.Column(db.Integer, primary_key=True)
    layout_id = db.Column(db.Integer, nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    render_image_url = db.Column(db.String(255), nullable=True)
    blueprint_url = db.Column(db.String(255), nullable=True)
    models_url = db.Column(db.String(255), nullable=True)
    price = db.Column(db.Float, nullable=False, default=0.0)
