from __future__ import annotations

from typing import Optional

from ...common.errors import NotFoundError, ValidationError
from ...infra.db import db
from ...models import User


class UserService:
    def list_users(self, page: int, per_page: int, role: Optional[str], status: Optional[str], keyword: Optional[str]) -> dict:
        query = User.query
        if role:
            query = query.filter(User.role == role)
        if status not in (None, ""):
            query = query.filter(User.status == int(status))
        if keyword:
            like = f"%{keyword}%"
            query = query.filter(
                (User.username.like(like))
                | (User.phone.like(like))
                | (User.email.like(like))
                | (User.real_name.like(like))
            )
        pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
        return {
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "users": [self._to_dict(user) for user in pagination.items],
        }

    def get_user(self, user_id: int) -> dict:
        user = User.query.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        return self._to_dict(user)

    def create_user(self, payload: dict) -> dict:
        for field in ("username", "password", "phone", "role"):
            if not payload.get(field):
                raise ValidationError(f"missing field: {field}")
        if User.query.filter_by(username=payload["username"]).first():
            raise ValidationError("username already exists")
        if User.query.filter_by(phone=payload["phone"]).first():
            raise ValidationError("phone already exists")
        user = User(
            username=payload["username"],
            phone=payload["phone"],
            role=payload["role"],
            email=payload.get("email"),
            real_name=payload.get("real_name"),
            status=int(payload.get("status", 1)),
        )
        user.set_password(payload["password"])
        db.session.add(user)
        db.session.commit()
        return self._to_dict(user)

    def update_user(self, user_id: int, payload: dict) -> dict:
        user = User.query.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        if payload.get("username") and payload["username"] != user.username and User.query.filter_by(username=payload["username"]).first():
            raise ValidationError("username already exists")
        if payload.get("phone") and payload["phone"] != user.phone and User.query.filter_by(phone=payload["phone"]).first():
            raise ValidationError("phone already exists")
        for attr in ("username", "phone", "email", "real_name", "role"):
            if attr in payload:
                setattr(user, attr, payload[attr])
        if "status" in payload:
            user.status = int(payload["status"])
        if payload.get("password"):
            user.set_password(payload["password"])
        db.session.commit()
        return self._to_dict(user)

    def delete_user(self, user_id: int) -> None:
        user = User.query.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        db.session.delete(user)
        db.session.commit()

    def update_status(self, user_id: int, status: int) -> dict:
        user = User.query.get(user_id)
        if user is None:
            raise NotFoundError("user not found")
        if status not in (0, 1):
            raise ValidationError("invalid status")
        user.status = status
        db.session.commit()
        return self._to_dict(user)

    def batch_delete(self, user_ids: list[int]) -> int:
        users = User.query.filter(User.id.in_(user_ids)).all()
        for user in users:
            db.session.delete(user)
        db.session.commit()
        return len(users)

    def _to_dict(self, user: User) -> dict:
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
            "create_time": user.created_at.strftime("%Y-%m-%d %H:%M:%S") if user.created_at else None,
        }
