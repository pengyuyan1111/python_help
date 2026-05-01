from datetime import datetime, timedelta
from typing import Optional

from ...common.errors import ValidationError
from ...infra.storage import promote_temp_image
from .repository import OrderRepository
from .schemas import CreateOrderPayload, LegacySubmitPayload


class OrderService:
    def __init__(self, repository: Optional[OrderRepository] = None):
        self.repository = repository or OrderRepository()

    def create_order(self, payload: CreateOrderPayload) -> dict:
        session = self.repository.get_recognition_session(payload.recognition_token)
        if session is None:
            raise ValidationError("invalid recognition token", code="INVALID_RECOGNITION_TOKEN")
        if session.is_promoted:
            raise ValidationError("recognition image already promoted", code="IMAGE_ALREADY_PROMOTED")

        order = self.repository.create_order(
            customer_name=payload.customer_name,
            phone=payload.phone,
            address=payload.address,
            recognition_token=payload.recognition_token,
        )

        final_path = promote_temp_image(
            temp_path=session.temp_image_path,
            order_id=order.id,
            original_name=session.original_filename,
        )
        asset = self.repository.create_image_asset(
            order_id=order.id,
            recognition_session_id=session.id,
            file_path=final_path,
            original_filename=session.original_filename,
            mime_type=session.mime_type,
            size_bytes=session.size_bytes,
        )

        session.is_promoted = True
        session.temp_image_path = final_path
        self.repository.save_session(session)

        return {
            "order_id": order.id,
            "status": order.status,
            "recognition_token": payload.recognition_token,
            "image_asset_id": asset.id,
            "image_path": asset.file_path,
        }

    def submit_legacy_order(self, payload: LegacySubmitPayload) -> dict:
        data = payload.data
        selected_solution_ids = data.get("selectedSolutions", []) or []
        cart_products = data.get("cartProducts", []) or []
        service_type = data.get("serviceType")

        if self._is_layout_submission(data):
            layout = self.repository.create_layout_selection(
                {
                    "recognition_type": self._infer_room_type(service_type, data),
                    "layout": data.get("layout") or data.get("layout_type"),
                    "style": data.get("style") or data.get("layout_style"),
                    "length": data.get("length") or data.get("room_length"),
                    "width": data.get("width") or data.get("room_width"),
                    "height": data.get("height") or data.get("room_height"),
                    "area": data.get("area") or data.get("room_area"),
                    "recognition_confidence": data.get("recognition_confidence"),
                    "original_image_path": data.get("original_image_path"),
                }
            )
            return {
                "success": True,
                "message": "layout selection saved",
                "layout_id": layout.id,
            }

        order_items = []
        total_amount = 0.0

        for solution_id in selected_solution_ids:
            try:
                parsed_id = int(solution_id)
            except (TypeError, ValueError):
                continue
            solution = self.repository.get_layout_solution(parsed_id)
            price = float(getattr(solution, "price", 0.0) or 0.0)
            title = (
                getattr(solution, "title", None)
                or getattr(solution, "name", None)
                or f"solution-{parsed_id}"
            )
            total_amount += price
            order_items.append(
                {
                    "item_type": "solution",
                    "item_id": parsed_id,
                    "item_name": title,
                    "quantity": 1,
                    "price": price,
                    "subtotal": price,
                }
            )

        for product in cart_products:
            quantity = int(product.get("quantity", 1))
            price = float(product.get("price", 0.0))
            subtotal = round(quantity * price, 2)
            total_amount += subtotal
            raw_id = product.get("id", 0)
            try:
                item_id = int(str(raw_id).split("-")[0])
            except ValueError:
                item_id = 0
            order_items.append(
                {
                    "item_type": "product",
                    "item_id": item_id,
                    "item_name": product.get("name", "unknown product"),
                    "quantity": quantity,
                    "price": price,
                    "subtotal": subtotal,
                }
            )

        if not order_items:
            raise ValidationError("no valid order items were found")

        order = self.repository.create_legacy_order(data, total_amount=total_amount)
        self.repository.add_order_items(order.id, order_items)

        recognition_token = data.get("recognition_token")
        image_path = None
        if recognition_token:
            session = self.repository.get_recognition_session(recognition_token)
            if session and not session.is_promoted:
                final_path = promote_temp_image(
                    temp_path=session.temp_image_path,
                    order_id=order.id,
                    original_name=session.original_filename,
                )
                asset = self.repository.create_image_asset(
                    order_id=order.id,
                    recognition_session_id=session.id,
                    file_path=final_path,
                    original_filename=session.original_filename,
                    mime_type=session.mime_type,
                    size_bytes=session.size_bytes,
                )
                session.is_promoted = True
                session.temp_image_path = final_path
                self.repository.save_session(session)
                image_path = asset.file_path

        return {
            "success": True,
            "message": "order created",
            "order_id": order.id,
            "image_path": image_path,
        }

    def _is_layout_submission(self, data: dict) -> bool:
        service_type = str(data.get("serviceType") or "").lower()
        if service_type in {"bathroom_custom", "kitchen_custom", "bedroom_custom"}:
            return True

        has_layout = bool(data.get("layout") or data.get("layout_type"))
        has_dimensions = any(
            data.get(key) not in (None, "", 0, "0")
            for key in ("length", "width", "height", "room_length", "room_width", "room_height")
        )
        has_order_items = bool((data.get("selectedSolutions") or []) or (data.get("cartProducts") or []))
        return has_layout and has_dimensions and not has_order_items

    def _infer_room_type(self, service_type, data: dict) -> str:
        value = str(service_type or "").lower()
        if "bathroom" in value:
            return "bathroom"
        if "bedroom" in value:
            return "bedroom"
        if "kitchen" in value:
            return "kitchen"

        recognition_type = str(data.get("recognition_type") or "").lower()
        if recognition_type in {"bathroom", "bedroom", "kitchen"}:
            return recognition_type

        layout = str(data.get("layout") or data.get("layout_type") or "")
        if "卫" in layout:
            return "bathroom"
        if "卧" in layout:
            return "bedroom"
        if "厨" in layout:
            return "kitchen"
        return "custom"

    def list_orders(self, page: int, per_page: int) -> dict:
        pagination = self.repository.paginate_orders(page, per_page)
        return {
            "total": pagination.total,
            "orders": [self._order_to_dict(order) for order in pagination.items],
        }

    def get_order_detail(self, order_id: int) -> dict:
        order = self.repository.get_order(order_id)
        if order is None:
            raise ValidationError("order not found", status_code=404, code="ORDER_NOT_FOUND")
        progress = self.repository.list_progress(order.id)
        return {
            "order": self._order_to_dict(order),
            "progress": [self._progress_to_dict(item) for item in progress],
        }

    def update_order_status(self, order_id: int, status: str) -> dict:
        order = self.repository.get_order(order_id)
        if order is None:
            raise ValidationError("order not found", status_code=404, code="ORDER_NOT_FOUND")
        if status not in {"pending", "processing", "completed", "cancelled"}:
            raise ValidationError("invalid order status")
        order.status = status
        self.repository.save_order(order)
        progress = self.repository.create_progress(order.id, f"order status updated to {status}")
        return {"order": self._order_to_dict(order), "progress_item": self._progress_to_dict(progress)}

    def delete_order(self, order_id: int) -> None:
        order = self.repository.get_order(order_id)
        if order is None:
            raise ValidationError("order not found", status_code=404, code="ORDER_NOT_FOUND")
        self.repository.delete_order(order)

    def cleanup_expired_pending_orders(self, timeout_minutes: int = 30) -> int:
        cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)
        return self.repository.delete_expired_pending_orders(cutoff)

    def batch_delete_orders(self, order_ids: list[int]) -> int:
        deleted = 0
        for order_id in order_ids:
            order = self.repository.get_order(order_id)
            if order is not None:
                self.repository.delete_order(order)
                deleted += 1
        return deleted

    def _order_to_dict(self, order) -> dict:
        return {
            "id": order.id,
            "name": order.customer_name,
            "customer_name": order.customer_name,
            "phone": order.phone,
            "address": order.address,
            "service_type": order.service_type,
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": order.created_at.strftime("%Y-%m-%d %H:%M:%S") if order.created_at else None,
            "recognition_token": order.recognition_token,
            "items": [self._item_to_dict(item) for item in getattr(order, "items", [])],
        }

    def _item_to_dict(self, item) -> dict:
        return {
            "id": item.id,
            "item_type": item.item_type,
            "item_id": item.item_id,
            "item_name": item.item_name,
            "quantity": item.quantity,
            "price": item.price,
            "subtotal": item.subtotal,
        }

    def _progress_to_dict(self, item) -> dict:
        return {
            "id": item.id,
            "order_id": item.order_id,
            "content": item.content,
            "time": item.created_at.strftime("%Y-%m-%d %H:%M:%S") if item.created_at else None,
        }
