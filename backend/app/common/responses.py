from flask import jsonify


def success_response(data=None, message: str = "ok", status_code: int = 200):
    payload = {
        "success": True,
        "message": message,
        "data": data or {},
    }
    return jsonify(payload), status_code


def error_response(message: str, code: str = "ERROR", status_code: int = 400, errors=None):
    payload = {
        "success": False,
        "code": code,
        "message": message,
        "errors": errors or [],
    }
    return jsonify(payload), status_code
