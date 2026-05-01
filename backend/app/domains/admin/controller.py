from __future__ import annotations

from functools import wraps

from flask import Blueprint, jsonify, render_template, request, session

from .service import AdminService


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return jsonify({"success": False, "message": "admin login required"}), 401
        return view(*args, **kwargs)

    return wrapped


@admin_bp.get("/login")
def login_page():
    return render_template("admin/login.html")


@admin_bp.get("/")
@admin_bp.get("/index")
def index_page():
    return render_template("admin/index.html")


@admin_bp.get("/users")
def users_page():
    return render_template("admin/users.html")


@admin_bp.get("/roles")
def roles_page():
    return render_template("admin/roles.html")


@admin_bp.get("/records")
def records_page():
    return render_template("admin/records.html")


@admin_bp.get("/models")
def models_page():
    return render_template("admin/models.html")


@admin_bp.get("/logs")
def logs_page():
    return render_template("admin/logs.html")


@admin_bp.post("/api/login")
def api_login():
    payload = request.get_json(silent=True) or {}
    username = payload.get("username")
    password = payload.get("password")
    if username == "admin" and password == "admin123":
        session["admin_logged_in"] = True
        session["admin_username"] = username
        return jsonify({"success": True, "message": "login successful"})
    return jsonify({"success": False, "message": "invalid credentials"}), 401


@admin_bp.post("/api/logout")
def api_logout():
    session.pop("admin_logged_in", None)
    session.pop("admin_username", None)
    return jsonify({"success": True, "message": "logout successful"})


@admin_bp.get("/api/dashboard")
@login_required
def api_dashboard():
    service = AdminService()
    return jsonify({"success": True, "data": service.dashboard()})


@admin_bp.get("/api/recognition-statistics")
@login_required
def api_recognition_statistics():
    service = AdminService()
    payload = service.recognition_statistics()
    return jsonify({"success": True, **payload, "data": payload})


@admin_bp.get("/api/model-info")
@login_required
def api_model_info():
    service = AdminService()
    payload = service.model_info()
    return jsonify({"success": True, **payload, "data": payload})


@admin_bp.get("/api/system-info")
@login_required
def api_system_info():
    payload = AdminService().system_info()
    return jsonify({"success": True, **payload})


@admin_bp.get("/api/users-list")
@login_required
def api_users_list():
    users = AdminService().users_list()
    return jsonify({"success": True, "users": users})


@admin_bp.get("/api/visits")
@login_required
def api_visits():
    payload = AdminService().visits(request.args.get("date"))
    return jsonify({"success": True, **payload})


@admin_bp.get("/api/logs/analysis")
@login_required
def api_logs_analysis():
    payload = AdminService().log_analysis(request.args.get("date"), request.args.get("type"))
    return jsonify({"success": True, **payload})


@admin_bp.get("/api/logs")
@login_required
def api_logs():
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 10))
    payload = AdminService().logs(request.args.get("type", "operation"), page=page, limit=limit)
    return jsonify(payload)
