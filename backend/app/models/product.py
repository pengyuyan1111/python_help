from ..infra.db import db
from .base import TimestampMixin


class ProductCategory(db.Model, TimestampMixin):
    __tablename__ = "product_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.Integer, nullable=False, default=1)


class Product(db.Model, TimestampMixin):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    source_table = db.Column(db.String(120), nullable=True)
    source_row_id = db.Column(db.String(120), nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey("product_categories.id"), nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    image = db.Column(db.String(500), nullable=True)
    unit = db.Column(db.String(50), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Float, nullable=False, default=0.0)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    parameter = db.Column(db.Text, nullable=True)
    remark = db.Column(db.Text, nullable=True)
    model_url = db.Column(db.String(500), nullable=True)
    status = db.Column(db.Integer, nullable=False, default=1)

    category = db.relationship("ProductCategory", lazy="joined")
