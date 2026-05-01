from __future__ import annotations

from typing import Optional

from .repository import ProductRepository


class ProductService:
    def __init__(self, repository: Optional[ProductRepository] = None):
        self.repository = repository or ProductRepository()

    def get_all_products(self) -> list[dict]:
        return self.repository.fetch_all_products()

    def get_products_by_category(self, category_id: int) -> list[dict]:
        return self.repository.fetch_products_by_category(category_id)
