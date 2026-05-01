from ..infra.db import db
from .base import TimestampMixin


class Order(db.Model, TimestampMixin):
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(32), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    address_province = db.Column(db.String(50), nullable=True)
    address_city = db.Column(db.String(50), nullable=True)
    address_district = db.Column(db.String(50), nullable=True)
    address_detail = db.Column(db.String(255), nullable=True)
    service_type = db.Column(db.String(100), nullable=True)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    room_type = db.Column(db.String(50), nullable=True)
    room_layout = db.Column(db.String(50), nullable=True)
    room_style = db.Column(db.String(50), nullable=True)
    original_images = db.Column(db.Text, nullable=True)
    layout_selection_id = db.Column(db.Integer, db.ForeignKey("layout_selections.id"), nullable=True)
    account_id = db.Column(db.Integer, nullable=True)
    recognition_record_ids = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(32), nullable=False, default="pending")
    recognition_token = db.Column(db.String(64), nullable=True, index=True)

    items = db.relationship("OrderItem", backref="order", lazy=True, cascade="all, delete-orphan")


class OrderItem(db.Model, TimestampMixin):
    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    item_type = db.Column(db.String(20), nullable=False)
    item_id = db.Column(db.Integer, nullable=False, default=0)
    item_name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Float, nullable=False, default=0.0)
    subtotal = db.Column(db.Float, nullable=False, default=0.0)


class OrderProgress(db.Model, TimestampMixin):
    __tablename__ = "order_progress"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    content = db.Column(db.String(200), nullable=False)
