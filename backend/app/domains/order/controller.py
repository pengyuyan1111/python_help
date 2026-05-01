from flask import Blueprint, jsonify, request, session

from ...common.errors import ValidationError
from ...common.responses import success_response
from ...infra.db import db
from ...models import LayoutSolution, Order, OrderItem, User
from .schemas import CreateOrderPayload, LegacySubmitPayload
from .service import OrderService


order_bp = Blueprint("order", __name__)


@order_bp.post("/orders")
def create_order():
    payload = request.get_json(silent=True) or {}
    required_fields = ("customer_name", "phone", "address", "recognition_token")
    missing = [field for field in required_fields if not payload.get(field)]
    if missing:
        raise ValidationError(f"missing fields: {', '.join(missing)}")

    service = OrderService()
    result = service.create_order(
        CreateOrderPayload(
            customer_name=payload["customer_name"],
            phone=payload["phone"],
            address=payload["address"],
            recognition_token=payload["recognition_token"],
        )
    )
    return success_response(result, message="order created", status_code=201)


@order_bp.post("/create-order")
def create_order_compat():
    payload = request.get_json(silent=True) or {}
    user = User.query.get(session.get("user_id")) if session.get("user_id") else None

    customer_name = user.username if user else "guest"
    phone = user.phone if user else "未绑定手机号"
    address = "待补充地址"
    order = Order(
        customer_name=customer_name,
        phone=phone,
        address=address,
        status="pending",
        service_type="solution_bundle",
        total_amount=0.0,
    )
    db.session.add(order)
    db.session.flush()

    total_amount = 0.0
    for raw_id in payload.get("solution_ids", []) or []:
        try:
            item_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        solution = LayoutSolution.query.get(item_id)
        price = float(getattr(solution, "price", 0.0) or 0.0)
        item_name = (
            getattr(solution, "title", None)
            or getattr(solution, "name", None)
            or f"solution-{item_id}"
        )
        total_amount += price
        item = OrderItem(
            order_id=order.id,
            item_type="solution",
            item_id=item_id,
            item_name=item_name,
            quantity=1,
            price=price,
            subtotal=price,
        )
        db.session.add(item)
    for product in payload.get("cart_products", []) or payload.get("cartProducts", []) or []:
        try:
            quantity = int(product.get("quantity", 1))
        except (TypeError, ValueError):
            quantity = 1
        if quantity <= 0:
            continue
        price = float(product.get("price", 0.0) or 0.0)
        subtotal = round(quantity * price, 2)
        total_amount += subtotal
        raw_product_id = product.get("id", 0)
        try:
            product_id = int(str(raw_product_id).split("-")[0])
        except (TypeError, ValueError):
            product_id = 0
        item = OrderItem(
            order_id=order.id,
            item_type="product",
            item_id=product_id,
            item_name=product.get("name", "product"),
            quantity=quantity,
            price=price,
            subtotal=subtotal,
        )
        db.session.add(item)
    order.total_amount = total_amount
    db.session.commit()
    return jsonify({"success": True, "order_id": order.id, "message": "订单创建成功"})


@order_bp.post("/submit")
def submit_legacy_order():
    payload = request.get_json(silent=True) or {}
    service = OrderService()
    result = service.submit_legacy_order(LegacySubmitPayload(data=payload))
    legacy_payload = {"success": True, **result}
    return jsonify(legacy_payload), 201


@order_bp.get("/orders")
def list_orders():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    data = OrderService().list_orders(page=page, per_page=per_page)
    return success_response(data)


@order_bp.post("/orders/update-status")
def update_order_status():
    payload = request.get_json(silent=True) or {}
    result = OrderService().update_order_status(int(payload.get("order_id")), payload.get("status", ""))
    return success_response(result)


@order_bp.get("/orders/<int:order_id>")
def get_order_detail(order_id: int):
    return success_response(OrderService().get_order_detail(order_id))


@order_bp.delete("/orders/<int:order_id>")
def delete_order(order_id: int):
    OrderService().delete_order(order_id)
    return success_response({"deleted": True})


@order_bp.post("/orders/batch-delete")
def batch_delete_orders():
    payload = request.get_json(silent=True) or {}
    deleted_count = OrderService().batch_delete_orders(payload.get("order_ids", []))
    return success_response({"deleted_count": deleted_count})


@order_bp.post("/orders/batch-link-user")
def batch_link_user():
    return jsonify({"success": True, "message": "当前版本暂未启用批量关联，已忽略该操作", "updated_count": 0})


@order_bp.get("/orders/export")
def export_orders():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 100))
    data = OrderService().list_orders(page=page, per_page=per_page)
    return jsonify({"success": True, "orders": data.get("orders", []), "total": data.get("total", 0)})
