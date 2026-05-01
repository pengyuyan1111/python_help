import unittest

from flask import Flask

from app.domains.product.repository import ProductRepository
from app.infra.db import db
from app.models import Product, ProductCategory


class ProductRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_TRACK_MODIFICATIONS=False,
        )
        db.init_app(self.app)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_fetch_products_by_category_reads_products_table(self):
        category = ProductCategory(id=2, name="bathroom", display_name="卫生间")
        db.session.add(category)
        db.session.add(
            Product(
                source_table="legacy_fushou",
                source_row_id="legacy-1",
                category_id=2,
                name="安全扶手",
                image="/static/images/fushou.jpg",
                unit="个",
                quantity=2,
                unit_price=120.5,
                total_amount=241.0,
                parameter="304不锈钢",
                remark="防滑",
                model_url="/static/models/fushou.glb",
            )
        )
        db.session.commit()

        products = ProductRepository().fetch_products_by_category(2)

        self.assertEqual(
            products,
            [
                {
                    "unique_id": "2-1",
                    "id": 1,
                    "category": 2,
                    "category_id": 2,
                    "category_name": "卫生间",
                    "image": "/static/images/fushou.jpg",
                    "name": "安全扶手",
                    "unit": "个",
                    "quantity": 2,
                    "unit_price": 120.5,
                    "total_amount": 241.0,
                    "parameter": "304不锈钢",
                    "remark": "防滑",
                    "model_url": "/static/models/fushou.glb",
                }
            ],
        )

    def test_fetch_all_products_returns_enabled_products_ordered_by_category(self):
        db.session.add(ProductCategory(id=1, name="bedroom", display_name="卧室"))
        db.session.add(ProductCategory(id=2, name="bathroom", display_name="卫生间"))
        db.session.add(Product(category_id=2, name="卫生间扶手", status=1, unit_price=80))
        db.session.add(Product(category_id=1, name="护理床", status=1, unit_price=1800))
        db.session.add(Product(category_id=1, name="停用商品", status=0, unit_price=1))
        db.session.commit()

        names = [item["name"] for item in ProductRepository().fetch_all_products()]

        self.assertEqual(names, ["护理床", "卫生间扶手"])


if __name__ == "__main__":
    unittest.main()
