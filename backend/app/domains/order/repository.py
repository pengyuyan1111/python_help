from datetime import datetime
from typing import Optional

from ...infra.db import db
from ...models import ImageAsset, LayoutSelection, LayoutSolution, Order, OrderItem, OrderProgress, RecognitionSession


class OrderRepository:
    def create_order(self, customer_name: str, phone: str, address: str, recognition_token: str) -> Order:
        order = Order(
            customer_name=customer_name,
            phone=phone,
            address=address,
            recognition_token=recognition_token,
            status="pending",
        )
        db.session.add(order)
        db.session.commit()
        return order

    def create_legacy_order(self, payload: dict, total_amount: float) -> Order:
        address = payload.get("address", {}) or {}
        order = Order(
            customer_name=payload.get("name", ""),
            phone=payload.get("phone", ""),
            address="".join(
                filter(
                    None,
                    [
                        address.get("province"),
                        address.get("city"),
                        address.get("district"),
                        address.get("detail"),
                    ],
                )
            ),
            address_province=address.get("province"),
            address_city=address.get("city"),
            address_district=address.get("district"),
            address_detail=address.get("detail"),
            service_type=payload.get("serviceType"),
            total_amount=round(total_amount, 2),
            room_type=payload.get("roomType"),
            room_layout=payload.get("layout"),
            room_style=payload.get("style"),
            recognition_token=payload.get("recognition_token"),
            status="pending",
        )
        db.session.add(order)
        db.session.commit()
        return order

    def add_order_items(self, order_id: int, items: list[dict]) -> list[OrderItem]:
        created_items = []
        for item in items:
            order_item = OrderItem(
                order_id=order_id,
                item_type=item["item_type"],
                item_id=item.get("item_id", 0),
                item_name=item["item_name"],
                quantity=item["quantity"],
                price=item["price"],
                subtotal=item["subtotal"],
            )
            db.session.add(order_item)
            created_items.append(order_item)
        db.session.commit()
        return created_items

    def create_layout_selection(self, payload: dict) -> LayoutSelection:
        layout = LayoutSelection(
            recognition_type=payload.get("recognition_type"),
            layout_type=payload.get("layout"),
            layout_style=payload.get("style"),
            room_length=payload.get("length"),
            room_width=payload.get("width"),
            room_height=payload.get("height"),
            room_area=payload.get("area"),
        )
        db.session.add(layout)
        db.session.commit()
        return layout

    def get_recognition_session(self, token: str) -> Optional[RecognitionSession]:
        return RecognitionSession.query.filter_by(token=token).first()

    def get_layout_solution(self, solution_id: int) -> Optional[LayoutSolution]:
        return LayoutSolution.query.get(solution_id)

    def create_image_asset(
        self,
        order_id: int,
        recognition_session_id: int,
        file_path: str,
        original_filename: str,
        mime_type: str,
        size_bytes: int,
    ) -> ImageAsset:
        asset = ImageAsset(
            order_id=order_id,
            recognition_session_id=recognition_session_id,
            file_path=file_path,
            original_filename=original_filename,
            mime_type=mime_type,
            size_bytes=size_bytes,
        )
        db.session.add(asset)
        db.session.commit()
        return asset

    def save_session(self, session: RecognitionSession) -> RecognitionSession:
        db.session.add(session)
        db.session.commit()
        return session

    def paginate_orders(self, page: int, per_page: int):
        return Order.query.order_by(Order.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    def get_order(self, order_id: int) -> Optional[Order]:
        return Order.query.get(order_id)

    def save_order(self, order: Order) -> Order:
        db.session.add(order)
        db.session.commit()
        return order

    def delete_order(self, order: Order) -> None:
        db.session.delete(order)
        db.session.commit()

    def delete_expired_pending_orders(self, cutoff: datetime) -> int:
        orders = Order.query.filter(Order.status == "pending", Order.created_at < cutoff).all()
        deleted_count = len(orders)
        for order in orders:
            db.session.delete(order)
        db.session.commit()
        return deleted_count

    def create_progress(self, order_id: int, content: str) -> OrderProgress:
        progress = OrderProgress(order_id=order_id, content=content)
        db.session.add(progress)
        db.session.commit()
        return progress

    def list_progress(self, order_id: int):
        return OrderProgress.query.filter_by(order_id=order_id).order_by(OrderProgress.created_at.asc()).all()
