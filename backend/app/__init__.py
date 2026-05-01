import site
import sys
from pathlib import Path
from types import SimpleNamespace

def _ensure_early_runtime_paths() -> None:
    user_site = site.getusersitepackages()
    if site.ENABLE_USER_SITE and user_site and user_site not in sys.path:
        site.addsitedir(user_site)

    extra_sites = [
        Path.home() / "AppData" / "Roaming" / "Python" / f"Python{sys.version_info.major}{sys.version_info.minor}" / "site-packages",
        Path.home() / "AppData" / "Roaming" / "Python" / "Python39" / "site-packages",
    ]
    for extra_site in extra_sites:
        extra_site_str = str(extra_site)
        if extra_site_str in sys.path:
            continue
        try:
            site.addsitedir(extra_site_str)
        except Exception:
            continue


_ensure_early_runtime_paths()

from flask import Flask, render_template, request, session


def _ensure_runtime_paths() -> None:
    user_site = site.getusersitepackages()
    if site.ENABLE_USER_SITE and user_site and user_site not in sys.path:
        site.addsitedir(user_site)

    # Allow this file to be executed directly for local debugging.
    package_root = Path(__file__).resolve().parent.parent
    if str(package_root) not in sys.path:
        sys.path.insert(0, str(package_root))


_ensure_runtime_paths()

from app.common.errors import register_error_handlers
from app.config.settings import get_config
from app.infra.db import db


def create_app(config_name: str = "development") -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(get_config(config_name))

    db.init_app(app)
    register_error_handlers(app)

    from app.domains.account.controller import account_bp
    from app.domains.admin.controller import admin_bp
    from app.domains.admin.controller import (
        api_logs,
        api_logs_analysis,
        api_model_info,
        api_recognition_statistics,
        api_system_info,
        api_users_list,
        api_visits,
    )
    from app.domains.auth.controller import auth_bp
    from app.domains.layout.controller import layout_bp
    from app.domains.order.controller import (
        batch_delete_orders,
        batch_link_user,
        create_order_compat,
        delete_order,
        export_orders,
        get_order_detail,
        list_orders,
        order_bp,
        submit_legacy_order,
        update_order_status,
    )
    from app.domains.product.controller import product_bp
    from app.domains.recognition.controller import recognition_bp

    app.register_blueprint(admin_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(layout_bp)
    app.register_blueprint(recognition_bp)
    app.register_blueprint(order_bp, url_prefix="/api/v1")
    app.register_blueprint(product_bp)
    app.register_blueprint(account_bp)
    app.add_url_rule("/api/orders", view_func=list_orders, methods=["GET"], endpoint="list_orders_compat")
    app.add_url_rule("/api/orders/update-status", view_func=update_order_status, methods=["POST"], endpoint="update_order_status_compat")
    app.add_url_rule("/api/orders/<int:order_id>", view_func=get_order_detail, methods=["GET"], endpoint="get_order_detail_compat")
    app.add_url_rule("/api/orders/<int:order_id>", view_func=delete_order, methods=["DELETE"], endpoint="delete_order_compat")
    app.add_url_rule("/api/orders/batch-delete", view_func=batch_delete_orders, methods=["POST"], endpoint="batch_delete_orders_compat")
    app.add_url_rule("/api/orders/batch-link-user", view_func=batch_link_user, methods=["POST"], endpoint="batch_link_user_compat")
    app.add_url_rule("/api/orders/export", view_func=export_orders, methods=["GET"], endpoint="export_orders_compat")
    app.add_url_rule("/api/submit", view_func=submit_legacy_order, methods=["POST"], endpoint="submit_legacy_order_compat")
    app.add_url_rule("/api/create-order", view_func=create_order_compat, methods=["POST"], endpoint="create_order_compat_alias")
    app.add_url_rule("/api/users-list", view_func=api_users_list, methods=["GET"], endpoint="api_users_list_compat")
    app.add_url_rule("/api/visits", view_func=api_visits, methods=["GET"], endpoint="api_visits_compat")
    app.add_url_rule("/api/logs/analysis", view_func=api_logs_analysis, methods=["GET"], endpoint="api_logs_analysis_compat")
    app.add_url_rule("/api/system-info", view_func=api_system_info, methods=["GET"], endpoint="api_system_info_compat")
    app.add_url_rule("/api/model-info", view_func=api_model_info, methods=["GET"], endpoint="api_model_info_compat")
    app.add_url_rule("/api/recognition-statistics", view_func=api_recognition_statistics, methods=["GET"], endpoint="api_recognition_statistics_compat")
    app.add_url_rule("/api/logs", view_func=api_logs, methods=["GET"], endpoint="api_logs_compat")

    with app.app_context():
        db.create_all()
        _seed_default_user()

    @app.context_processor
    def inject_current_user():
        from app.models import User

        user_id = session.get("user_id")
        user = User.query.get(user_id) if user_id else None
        if user is None:
            user = SimpleNamespace(
                id=None,
                username="guest",
                phone="",
                email=None,
                real_name=None,
                avatar=None,
                role="guest",
                status=0,
                is_authenticated=False,
            )
        else:
            user.is_authenticated = True
        return {"current_user": user}

    @app.before_request
    def cleanup_expired_unpaid_orders():
        if "order" not in request.path and "cart_summary" not in request.path:
            return None
        from app.domains.order.service import OrderService

        OrderService().cleanup_expired_pending_orders(
            timeout_minutes=app.config["ORDER_UNPAID_TIMEOUT_MINUTES"]
        )
        return None

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/news")
    def news_list():
        return render_template("news_list.html")

    @app.get("/product_selection")
    def product_selection_page():
        return render_template("product_selection.html")

    @app.get("/cart_summary")
    def cart_summary_page():
        return render_template("cart_summary.html")

    @app.get("/solutions_summary")
    def solutions_summary_page():
        return render_template("solutions_summary.html")

    @app.get("/health")
    def health() -> dict:
        return {"success": True, "message": "ok"}

    return app


def _seed_default_user() -> None:
    from app.models import User

    demo_phone = "13800138000"
    existing = User.query.filter_by(username="demo").first()
    if existing is None:
        existing = User.query.filter_by(phone=demo_phone).first()
    if existing is not None:
        return

    user = User(
        username="demo",
        phone=demo_phone,
        role="user",
        email="demo@example.com",
        real_name="Demo User",
        status=1,
    )
    user.set_password("123456")
    db.session.add(user)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()


if __name__ == "__main__":
    application = create_app()
    application.run(host="0.0.0.0", port=5000, debug=True)
