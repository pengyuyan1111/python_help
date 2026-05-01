from __future__ import annotations

from typing import Optional

from ...infra.db import db
from ...models import Account


class AccountRepository:
    def list_accounts(self, page: int, per_page: int, status: Optional[str], keyword: Optional[str]):
        query = Account.query
        if status:
            query = query.filter(Account.status == status)
        if keyword:
            like_keyword = f"%{keyword}%"
            query = query.filter(
                (Account.name.like(like_keyword))
                | (Account.phone.like(like_keyword))
                | (Account.address_detail.like(like_keyword))
            )
        return query.order_by(Account.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    def get_by_id(self, account_id: int) -> Optional[Account]:
        return Account.query.get(account_id)

    def save(self, account: Account) -> Account:
        db.session.add(account)
        db.session.commit()
        return account

    def delete(self, account: Account) -> None:
        db.session.delete(account)
        db.session.commit()
