from flask import Blueprint, jsonify

from .service import ProductService


product_bp = Blueprint("product", __name__)


@product_bp.get("/api/products/all")
def get_all_products():
    service = ProductService()
    return jsonify({"success": True, "products": service.get_all_products()})


@product_bp.get("/api/products/<int:category_id>")
def get_products(category_id: int):
    service = ProductService()
    return jsonify({"success": True, "products": service.get_products_by_category(category_id)})
