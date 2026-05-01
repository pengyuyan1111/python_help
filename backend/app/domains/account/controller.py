from flask import Blueprint, jsonify, request

from .service import AccountService


account_bp = Blueprint("account", __name__)


@account_bp.get("/api/accounts")
def list_accounts():
    service = AccountService()
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    status = request.args.get("status")
    keyword = request.args.get("keyword")
    return jsonify({"success": True, **service.list_accounts(page=page, per_page=per_page, status=status, keyword=keyword)})


@account_bp.get("/api/accounts/<int:account_id>")
def get_account(account_id: int):
    service = AccountService()
    return jsonify({"success": True, "account": service.get_account(account_id)})


@account_bp.put("/api/accounts/<int:account_id>/status")
def update_account_status(account_id: int):
    service = AccountService()
    payload = request.get_json(silent=True) or {}
    account = service.update_status(account_id, status=payload.get("status", ""), remark=payload.get("remark"))
    return jsonify({"success": True, "message": "account status updated", "account": account})


@account_bp.delete("/api/accounts/<int:account_id>")
def delete_account(account_id: int):
    service = AccountService()
    service.delete_account(account_id)
    return jsonify({"success": True, "message": "account deleted"})


@account_bp.post("/api/accounts/batch-delete")
def batch_delete_accounts():
    payload = request.get_json(silent=True) or {}
    deleted_count = 0
    service = AccountService()
    for account_id in payload.get("account_ids", []):
        try:
            service.delete_account(int(account_id))
            deleted_count += 1
        except Exception:
            continue
    return jsonify({"success": True, "deleted_count": deleted_count})
