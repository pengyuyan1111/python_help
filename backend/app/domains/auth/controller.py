from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from ...infra.db import db
from ...models import Order, OrderProgress, User
from .service import UserService
from .verification import SmsSendError, SpugSmsSender, VerificationCodeService


auth_bp = Blueprint("auth", __name__)


def _get_current_user() -> Optional[User]:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return User.query.get(user_id)


def _user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "phone": user.phone,
        "email": user.email,
        "real_name": user.real_name,
        "role": user.role,
        "avatar": user.avatar,
        "status": user.status,
        "last_login": user.last_login.strftime("%Y-%m-%d %H:%M:%S") if user.last_login else None,
    }


def _require_user():
    user = _get_current_user()
    if user is None:
        return None, (jsonify({"success": False, "error": "请先登录"}), 401)
    return user, None


@auth_bp.get("/api/check-auth")
def check_auth():
    user = _get_current_user()
    if user is None:
        return jsonify({"authenticated": False})
    return jsonify({"authenticated": True, "user": _user_to_dict(user)})


@auth_bp.post("/api/login")
def login():
    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""

    if not username or not password:
        return jsonify({"success": False, "error": "用户名和密码不能为空"}), 400

    user = User.query.filter((User.username == username) | (User.phone == username)).first()
    if user is None or not user.check_password(password):
        return jsonify({"success": False, "error": "用户名或密码错误"}), 401
    if user.status != 1:
        return jsonify({"success": False, "error": "账户已被禁用"}), 403

    user.last_login = datetime.utcnow()
    db.session.commit()

    session["user_id"] = user.id
    session["username"] = user.username
    session["user_phone"] = user.phone
    session.permanent = bool(payload.get("remember", True))

    return jsonify({"success": True, "user": _user_to_dict(user)})


@auth_bp.post("/api/logout")
def logout():
    for key in ("user_id", "username", "user_phone"):
        session.pop(key, None)
    return jsonify({"success": True, "message": "已退出登录"})


@auth_bp.post("/api/send_verification_code")
def send_verification_code():
    payload = request.get_json(silent=True) or {}
    phone = (payload.get("phone") or "").strip()
    if not phone:
        return jsonify({"success": False, "error": "手机号不能为空"}), 400
    if User.query.filter_by(phone=phone).first():
        return jsonify({"success": False, "error": "该手机号已注册"}), 400

    sender = SpugSmsSender(
        current_app.config["SMS_API_URL"],
        platform_name=current_app.config["SMS_PLATFORM_NAME"],
    )
    service = VerificationCodeService(
        sender=sender,
        expiry_minutes=current_app.config["SMS_CODE_EXPIRE_MINUTES"],
        template=current_app.config["SMS_CODE_TEMPLATE"],
    )
    try:
        result = service.send_code(phone)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except SmsSendError as exc:
        return jsonify({"success": False, "error": f"验证码发送失败: {exc}"}), 502
    return jsonify({"success": True, "message": "验证码已发送，请查收", **result})


@auth_bp.post("/api/send_password_reset_code")
def send_password_reset_code():
    payload = request.get_json(silent=True) or {}
    phone = (payload.get("phone") or "").strip()
    if not phone:
        return jsonify({"success": False, "error": "手机号不能为空"}), 400
    if User.query.filter_by(phone=phone).first() is None:
        return jsonify({"success": False, "error": "该手机号尚未注册"}), 404

    sender = SpugSmsSender(
        current_app.config["SMS_API_URL"],
        platform_name=current_app.config["SMS_PLATFORM_NAME"],
    )
    service = VerificationCodeService(
        sender=sender,
        expiry_minutes=current_app.config["SMS_CODE_EXPIRE_MINUTES"],
        template=current_app.config["SMS_CODE_TEMPLATE"],
    )
    try:
        result = service.send_code(phone)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except SmsSendError as exc:
        return jsonify({"success": False, "error": f"验证码发送失败: {exc}"}), 502
    return jsonify({"success": True, "message": "验证码已发送，请查收", **result})

@auth_bp.post("/api/register")
def register():
    payload = request.get_json(silent=True) or {}
    phone = (payload.get("phone") or "").strip()
    code = (payload.get("code") or "").strip()
    password = payload.get("password") or ""

    if not phone or not code or not password:
        return jsonify({"success": False, "error": "手机号、验证码和密码不能为空"}), 400
    if len(password) < 6:
        return jsonify({"success": False, "error": "密码长度不能少于6位"}), 400
    if User.query.filter_by(phone=phone).first():
        return jsonify({"success": False, "error": "该手机号已注册"}), 400

    service = VerificationCodeService(expiry_minutes=current_app.config["SMS_CODE_EXPIRE_MINUTES"])
    if not service.verify_code(phone, code):
        return jsonify({"success": False, "error": "验证码错误或已过期"}), 400

    username = phone
    if User.query.filter_by(username=username).first():
        username = f"user_{phone[-4:]}_{uuid4().hex[:4]}"

    user = User(username=username, phone=phone, role="user", status=1)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return jsonify({"success": True, "user": _user_to_dict(user)})


@auth_bp.post("/api/reset-password")
def reset_password():
    payload = request.get_json(silent=True) or {}
    phone = (payload.get("phone") or "").strip()
    code = (payload.get("code") or "").strip()
    password = payload.get("password") or ""

    if not phone or not code or not password:
        return jsonify({"success": False, "error": "手机号、验证码和新密码不能为空"}), 400
    if len(password) < 6:
        return jsonify({"success": False, "error": "密码长度不能少于6位"}), 400

    user = User.query.filter_by(phone=phone).first()
    if user is None:
        return jsonify({"success": False, "error": "该手机号尚未注册"}), 404

    service = VerificationCodeService(expiry_minutes=current_app.config["SMS_CODE_EXPIRE_MINUTES"])
    if not service.verify_code(phone, code):
        return jsonify({"success": False, "error": "验证码错误或已过期"}), 400

    user.set_password(password)
    db.session.commit()
    return jsonify({"success": True, "message": "密码已重置，请使用新密码登录"})

@auth_bp.get("/profile")
def profile_page():
    user = _get_current_user()
    if user is None:
        return redirect(url_for("home"))
    return render_template("profile.html", user=user)


@auth_bp.get("/my-orders")
def my_orders_page():
    user = _get_current_user()
    if user is None:
        return redirect(url_for("home"))

    orders = Order.query.filter_by(phone=user.phone).order_by(Order.created_at.desc()).all()
    return render_template("my_orders.html", orders=orders, current_user=user)


@auth_bp.get("/order_detail")
def order_detail_page():
    user = _get_current_user()
    if user is None:
        return redirect(url_for("home"))

    order_id = request.args.get("order_id", type=int)
    if not order_id:
        return redirect(url_for("auth.my_orders_page"))

    order = Order.query.get(order_id)
    if order is None or order.phone != user.phone:
        return redirect(url_for("auth.my_orders_page"))

    progress_records = OrderProgress.query.filter_by(order_id=order.id).order_by(OrderProgress.created_at.asc()).all()
    order_view = {
        "order_number": order.id,
        "status": order.status,
        "create_time": order.created_at,
        "service": order.service_type,
        "amount": order.total_amount,
        "room_type": order.room_type,
        "layout_id": order.layout_selection_id,
        "solution_id": None,
        "notes": None,
        "items": [
            {
                "item_type": item.item_type,
                "item_id": item.item_id,
                "item_name": item.item_name,
                "quantity": item.quantity,
                "price": item.price,
                "subtotal": item.subtotal,
            }
            for item in getattr(order, "items", [])
        ],
    }
    progress_view = [{"content": item.content, "time": item.created_at} for item in progress_records]
    return render_template("order_detail.html", order=order_view, progress_records=progress_view)


@auth_bp.get("/api/profile")
def get_profile():
    user, error = _require_user()
    if error:
        return error
    return jsonify({"success": True, "user": _user_to_dict(user)})


@auth_bp.put("/api/profile")
def update_profile():
    user, error = _require_user()
    if error:
        return error

    payload = request.get_json(silent=True) or {}
    old_password = payload.get("old_password")
    new_password = payload.get("new_password")

    if old_password or new_password:
        if not old_password or not new_password:
            return jsonify({"success": False, "error": "请完整填写密码信息"}), 400
        if not user.check_password(old_password):
            return jsonify({"success": False, "error": "当前密码错误"}), 400
        if len(new_password) < 6:
            return jsonify({"success": False, "error": "新密码长度不能少于6位"}), 400
        user.set_password(new_password)
    else:
        new_username = (payload.get("username") or user.username).strip()
        if not new_username:
            return jsonify({"success": False, "error": "用户名不能为空"}), 400
        existing_user = User.query.filter(User.username == new_username, User.id != user.id).first()
        if existing_user is not None:
            return jsonify({"success": False, "error": "用户名已存在"}), 400
        user.username = new_username
        user.email = (payload.get("email") or "").strip() or None
        user.real_name = (payload.get("real_name") or "").strip() or None
        session["username"] = user.username

    db.session.commit()
    return jsonify({"success": True, "user": _user_to_dict(user)})


@auth_bp.post("/api/profile/upload-avatar")
def upload_avatar():
    user, error = _require_user()
    if error:
        return error

    avatar = request.files.get("avatar")
    if avatar is None or not avatar.filename:
        return jsonify({"success": False, "error": "请选择头像文件"}), 400

    extension = Path(secure_filename(avatar.filename)).suffix.lower()
    if extension not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        return jsonify({"success": False, "error": "不支持的图片格式"}), 400

    avatar_dir = Path(current_app.static_folder) / "uploads" / "avatars"
    avatar_dir.mkdir(parents=True, exist_ok=True)
    filename = f"user_{user.id}_{uuid4().hex}{extension}"
    target = avatar_dir / filename
    avatar.save(target)

    user.avatar = f"/static/uploads/avatars/{filename}"
    db.session.commit()
    return jsonify({"success": True, "avatar_url": user.avatar})


@auth_bp.post("/api/orders/auto-link-by-name")
def auto_link_orders_by_name():
    user = _get_current_user()
    if user is None:
        return jsonify({"success": False, "message": "请先登录"}), 401

    return jsonify({"success": True, "success_count": 0, "message": "当前没有可自动关联的订单"})


@auth_bp.get("/api/users")
def list_users():
    service = UserService()
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    return jsonify(
        {
            "success": True,
            **service.list_users(
                page=page,
                per_page=per_page,
                role=request.args.get("role"),
                status=request.args.get("status"),
                keyword=request.args.get("keyword"),
            ),
        }
    )


@auth_bp.get("/api/users/<int:user_id>")
def get_user(user_id: int):
    return jsonify({"success": True, "user": UserService().get_user(user_id)})


@auth_bp.post("/api/users")
def create_user():
    return jsonify({"success": True, "user": UserService().create_user(request.get_json(silent=True) or {})})


@auth_bp.put("/api/users/<int:user_id>")
def update_user(user_id: int):
    return jsonify({"success": True, "user": UserService().update_user(user_id, request.get_json(silent=True) or {})})


@auth_bp.delete("/api/users/<int:user_id>")
def delete_user(user_id: int):
    UserService().delete_user(user_id)
    return jsonify({"success": True, "message": "user deleted"})


@auth_bp.put("/api/users/<int:user_id>/status")
def update_user_status(user_id: int):
    payload = request.get_json(silent=True) or {}
    user = UserService().update_status(user_id, int(payload.get("status", -1)))
    return jsonify({"success": True, "user": user})


@auth_bp.post("/api/users/batch-delete")
def batch_delete_users():
    payload = request.get_json(silent=True) or {}
    deleted_count = UserService().batch_delete(payload.get("user_ids", []))
    return jsonify({"success": True, "deleted_count": deleted_count})
