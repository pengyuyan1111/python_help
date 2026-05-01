from __future__ import annotations

from typing import Optional

from ...common.errors import NotFoundError, ValidationError
from .repository import AccountRepository


class AccountService:
    def __init__(self, repository: Optional[AccountRepository] = None):
        self.repository = repository or AccountRepository()

    def list_accounts(self, page: int, per_page: int, status: Optional[str], keyword: Optional[str]) -> dict:
        pagination = self.repository.list_accounts(page=page, per_page=per_page, status=status, keyword=keyword)
        return {
            "total": pagination.total,
            "page": page,
            "per_page": per_page,
            "accounts": [self._to_dict(account) for account in pagination.items],
        }

    def get_account(self, account_id: int) -> dict:
        account = self.repository.get_by_id(account_id)
        if account is None:
            raise NotFoundError("account not found")
        return self._to_dict(account)

    def update_status(self, account_id: int, status: str, remark: Optional[str] = None) -> dict:
        if status not in {"pending", "processed", "cancelled"}:
            raise ValidationError("invalid account status")
        account = self.repository.get_by_id(account_id)
        if account is None:
            raise NotFoundError("account not found")
        account.status = status
        if remark is not None:
            account.remark = remark
        self.repository.save(account)
        return self._to_dict(account)

    def delete_account(self, account_id: int) -> None:
        account = self.repository.get_by_id(account_id)
        if account is None:
            raise NotFoundError("account not found")
        self.repository.delete(account)

    def _to_dict(self, account) -> dict:
        return {
            "id": account.id,
            "name": account.name,
            "phone": account.phone,
            "address": {
                "province": account.address_province,
                "city": account.address_city,
                "district": account.address_district,
                "detail": account.address_detail,
            },
            "room_info": {
                "type": account.room_type,
                "area": account.room_area,
                "length": account.room_length,
                "width": account.room_width,
                "height": account.room_height,
                "photos": account.room_photos.split(",") if account.room_photos else [],
                "requirements": account.room_requirements,
            },
            "service_type": account.service_type,
            "service_need": account.service_need,
            "elderly_info": account.elderly_info,
            "status": account.status,
            "remark": account.remark,
            "create_time": account.created_at.strftime("%Y-%m-%d %H:%M:%S") if account.created_at else None,
            "update_time": account.updated_at.strftime("%Y-%m-%d %H:%M:%S") if account.updated_at else None,
        }
