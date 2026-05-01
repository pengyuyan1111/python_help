from __future__ import annotations

from pathlib import Path

from flask import current_app

from ...models import Product


class ProductRepository:
    def _normalize_image_url(self, value) -> str:
        fallback = "/static/images/empty-state.png"
        if value is None:
            return fallback

        image = str(value).strip()
        if not image:
            return fallback

        lower_image = image.lower()
        if lower_image.startswith(("http://", "https://", "/static/", "data:image/")):
            return image

        normalized = image.replace("\\", "/")
        if normalized.startswith("static/"):
            return f"/{normalized}"

        filename = Path(normalized).name
        if not filename:
            return fallback

        candidate = Path(current_app.static_folder) / "images" / filename
        if candidate.exists():
            return f"/static/images/{filename}"

        return fallback

    def fetch_products_by_category(self, category_id: int) -> list[dict]:
        products = (
            Product.query.filter_by(category_id=category_id, status=1)
            .order_by(Product.id.asc())
            .all()
        )
        return [self._to_dict(product, index=index) for index, product in enumerate(products, start=1)]

    def fetch_all_products(self) -> list[dict]:
        products = (
            Product.query.filter_by(status=1)
            .order_by(Product.category_id.asc(), Product.id.asc())
            .all()
        )
        return [self._to_dict(product, index=index) for index, product in enumerate(products, start=1)]

    def _to_dict(self, product: Product, index: int) -> dict:
        category = product.category
        category_name = category.display_name if category else ""
        category_id = int(product.category_id)
        return {
            "unique_id": f"{category_id}-{index}",
            "id": product.id,
            "category": category_id,
            "category_id": category_id,
            "category_name": category_name,
            "image": self._normalize_image_url(product.image),
            "name": product.name,
            "unit": product.unit or "",
            "quantity": int(product.quantity or 0),
            "unit_price": float(product.unit_price or 0.0),
            "total_amount": float(product.total_amount or 0.0),
            "parameter": product.parameter or "",
            "remark": product.remark or "",
            "model_url": product.model_url or "",
        }
