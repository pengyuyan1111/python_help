from __future__ import annotations

import argparse
import hashlib
import os
import sys
from decimal import InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Optional

import pymysql
import pyodbc


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


DEFAULT_PRODUCT_TABLES = [
    (1, "dbo.助听器"),
    (2, "dbo.护理床"),
    (3, "dbo.fushou"),
    (4, "dbo.轮椅"),
    (5, "dbo.fanghuadian"),
    (6, "dbo.jiaju"),
    (7, "dbo.jinjihujiao"),
    (8, "dbo.818fushouzuhe"),
    (9, "dbo.podao"),
    (10, "dbo.hulichuang"),
    (11, "dbo.qita"),
]

DEFAULT_CATEGORIES = [
    (1, "hearing", "助听器"),
    (2, "care_bed", "护理床"),
    (3, "handrail", "扶手"),
    (4, "wheelchair", "轮椅"),
    (5, "anti_slip", "防滑垫"),
    (6, "furniture", "家具"),
    (7, "emergency_call", "紧急呼叫"),
    (8, "handrail_set", "818扶手组合"),
    (9, "ramp", "坡道"),
    (10, "nursing_bed", "护理床"),
    (11, "other", "其他"),
]


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def mysql_database_url(database: str) -> str:
    user = env("MYSQL_USER", "root")
    password = env("MYSQL_PASSWORD")
    host = env("MYSQL_HOST", "127.0.0.1")
    port = env("MYSQL_PORT", "3306")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


def create_mysql_database(database: str) -> None:
    conn = pymysql.connect(
        host=env("MYSQL_HOST", "127.0.0.1"),
        port=int(env("MYSQL_PORT", "3306")),
        user=env("MYSQL_USER", "root"),
        password=env("MYSQL_PASSWORD"),
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        conn.close()


def sqlserver_connection():
    driver = env("PRODUCT_DB_DRIVER", "SQL Server")
    server = env("PRODUCT_DB_SERVER", "localhost")
    database = env("PRODUCT_DB_NAME", "GagaxinDB")
    trusted = env("PRODUCT_DB_TRUSTED_CONNECTION", "yes")
    user = env("PRODUCT_DB_USER")
    password = env("PRODUCT_DB_PASSWORD")

    if user:
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"UID={user};PWD={password};"
        )
    else:
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"Trusted_Connection={trusted};"
        )
    return pyodbc.connect(conn_str)


def table_ref(table_name: str) -> str:
    parts = [part.strip("[] ") for part in table_name.split(".") if part.strip()]
    return ".".join(f"[{part}]" for part in parts)


def fetch_rows(conn, table_name: str) -> list[dict[str, Any]]:
    cursor = conn.cursor()
    try:
        cursor.execute(f"SELECT * FROM {table_ref(table_name)}")
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


def first_value(row: dict[str, Any], names: Iterable[str], default: Any = None) -> Any:
    normalized = {str(key).lower(): value for key, value in row.items()}
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
        lowered = name.lower()
        if lowered in normalized and normalized[lowered] not in (None, ""):
            return normalized[lowered]
    return default


def to_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip()


def to_float(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError, InvalidOperation, AttributeError):
        return default


def to_int(value: Any, default: int = 0) -> int:
    if value in (None, ""):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def hash_password(password: str) -> str:
    salted = password + "gagaxin_salt"
    return hashlib.sha256(salted.encode()).hexdigest()


def normalize_password(value: Any) -> str:
    password = to_text(value)
    if len(password) == 64 and all(char in "0123456789abcdefABCDEF" for char in password):
        return password.lower()
    if password:
        return hash_password(password)
    return hash_password("123456")


def upsert_users(rows: list[dict[str, Any]]) -> int:
    from app.infra.db import db
    from app.models import User

    count = 0
    for row in rows:
        username = to_text(first_value(row, ["username", "user_name", "用户名", "账号", "name"]))
        phone = to_text(first_value(row, ["phone", "mobile", "手机号", "电话", "tel"]))
        if not username and phone:
            username = phone
        if not phone:
            phone = f"legacy_{to_text(first_value(row, ['id', 'ID'], str(count + 1)))}"
        if not username:
            username = phone

        user = User.query.filter((User.username == username) | (User.phone == phone)).first()
        if user is None:
            user = User(username=username, phone=phone)
            db.session.add(user)

        user.password = normalize_password(first_value(row, ["password", "密码", "pwd"], "123456"))
        user.email = to_text(first_value(row, ["email", "邮箱"]), None) or None
        user.real_name = to_text(first_value(row, ["real_name", "真实姓名", "姓名"]), None) or None
        user.role = to_text(first_value(row, ["role", "角色"], "user"), "user") or "user"
        user.avatar = to_text(first_value(row, ["avatar", "头像"]), None) or None
        user.status = to_int(first_value(row, ["status", "状态"], 1), 1)
        count += 1
    db.session.commit()
    return count


def upsert_layouts(selection_rows: list[dict[str, Any]], solution_rows: list[dict[str, Any]]) -> tuple[int, int]:
    from app.infra.db import db
    from app.models import LayoutSelection, LayoutSolution

    selection_count = 0
    for row in selection_rows:
        source_id = to_int(first_value(row, ["id", "ID", "layout_id", "方案ID"]), 0)
        layout = LayoutSelection.query.get(source_id) if source_id else None
        if layout is None:
            layout = LayoutSelection()
            if source_id:
                layout.id = source_id
            db.session.add(layout)

        layout.recognition_type = to_text(first_value(row, ["recognition_type", "room_type", "房间类型"]), None) or None
        layout.recognition_confidence = to_float(first_value(row, ["recognition_confidence", "confidence", "置信度"]), 0.0)
        layout.original_image_path = to_text(first_value(row, ["original_image_path", "image_path", "图片路径"]), None) or None
        layout.layout_type = to_text(first_value(row, ["layout_type", "方案类型"]), None) or None
        layout.layout_style = to_text(first_value(row, ["layout_style", "风格"]), None) or None
        layout.layout_color = to_text(first_value(row, ["layout_color", "颜色"]), None) or None
        layout.room_length = to_float(first_value(row, ["room_length", "length", "房间长度"]), 0.0)
        layout.room_width = to_float(first_value(row, ["room_width", "width", "房间宽度"]), 0.0)
        layout.room_height = to_float(first_value(row, ["room_height", "height", "房间高度"]), 0.0)
        layout.room_area = to_float(first_value(row, ["room_area", "area", "房间面积"]), 0.0)
        layout.special_requirements = to_text(first_value(row, ["special_requirements", "requirements", "特殊需求"]), None) or None
        layout.budget = to_float(first_value(row, ["budget", "预算"]), 0.0)
        layout.preferred_materials = to_text(first_value(row, ["preferred_materials", "materials", "偏好材料"]), None) or None
        layout.user_id = to_int(first_value(row, ["user_id", "用户ID"]), 0) or None
        selection_count += 1

    db.session.commit()

    solution_count = 0
    for row in solution_rows:
        source_id = to_int(first_value(row, ["id", "ID", "solution_id", "方案ID"]), 0)
        layout_id = to_int(first_value(row, ["layout_id", "selection_id", "布局ID"]), 0)
        if not layout_id:
            continue

        solution = LayoutSolution.query.get(source_id) if source_id else None
        if solution is None:
            solution = LayoutSolution(layout_id=layout_id)
            if source_id:
                solution.id = source_id
            db.session.add(solution)

        solution.layout_id = layout_id
        solution.title = to_text(first_value(row, ["title", "name", "方案名称", "标题"], "适老化改造方案"))
        solution.description = to_text(first_value(row, ["description", "desc", "描述"], "暂无描述"))
        solution.render_image_url = to_text(first_value(row, ["render_image_url", "image", "效果图"]), None) or None
        solution.blueprint_url = to_text(first_value(row, ["blueprint_url", "blueprint", "平面图"]), None) or None
        solution.models_url = to_text(
            first_value(
                row,
                [
                    "models_url",
                    "model_url",
                    "3d_model_url",
                    "model_path",
                    "models_path",
                    "模型",
                    "模型路径",
                    "3D模型",
                    "3D模型路径",
                ],
            ),
            None,
        ) or None
        solution.price = to_float(first_value(row, ["price", "价格", "amount"], 0.0), 0.0)
        solution_count += 1

    db.session.commit()
    return selection_count, solution_count


def seed_categories() -> None:
    from app.infra.db import db
    from app.models import ProductCategory

    for category_id, name, display_name in DEFAULT_CATEGORIES:
        category = ProductCategory.query.get(category_id)
        if category is None:
            category = ProductCategory(id=category_id, name=name, display_name=display_name)
            db.session.add(category)
        else:
            category.name = name
            category.display_name = display_name
        category.sort_order = category_id
        category.status = 1
    db.session.commit()


def upsert_products(conn) -> int:
    from app.infra.db import db
    from app.models import Product

    count = 0
    for category_id, source_table in DEFAULT_PRODUCT_TABLES:
        try:
            rows = fetch_rows(conn, source_table)
        except Exception as exc:
            print(f"[skip] cannot read product table {source_table}: {exc}")
            continue

        for index, row in enumerate(rows, start=1):
            name = to_text(first_value(row, ["产品名称", "name", "product_name", "浜у搧鍚嶇О"]))
            if not name:
                continue
            source_row_id = to_text(first_value(row, ["id", "ID"], str(index)))
            product = Product.query.filter_by(source_table=source_table, source_row_id=source_row_id).first()
            if product is None:
                product = Product(source_table=source_table, source_row_id=source_row_id)
                db.session.add(product)

            product.category_id = category_id
            product.name = name
            product.image = to_text(first_value(row, ["产品图片", "image", "浜у搧鍥剧墖"]), None) or None
            product.unit = to_text(first_value(row, ["单位", "unit", "鍗曚綅"]), None) or None
            product.quantity = to_int(first_value(row, ["数量", "quantity", "鏁伴噺"], 1), 1)
            product.unit_price = to_float(first_value(row, ["单价", "unit_price", "鍗曚环"], 0.0), 0.0)
            product.total_amount = to_float(first_value(row, ["金额", "total_amount", "閲戦"], 0.0), 0.0)
            product.parameter = to_text(first_value(row, ["参数", "parameter", "鍙傛暟"]), None) or None
            product.remark = to_text(first_value(row, ["备注", "remark", "澶囨敞"]), None) or None
            product.model_url = to_text(first_value(row, ["model_url", "模型路径"]), None) or None
            product.status = 1
            count += 1
    db.session.commit()
    return count


def optional_rows(conn, table_name: Optional[str]) -> list[dict[str, Any]]:
    if not table_name:
        return []
    try:
        return fetch_rows(conn, table_name)
    except Exception as exc:
        print(f"[skip] cannot read table {table_name}: {exc}")
        return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate selected SQL Server data to a new MySQL database.")
    parser.add_argument("--database", default=env("MYSQL_DATABASE", "help_old_man"))
    parser.add_argument("--users-table", default=env("SQLSERVER_USERS_TABLE", "dbo.users"))
    parser.add_argument("--layout-table", default=env("SQLSERVER_LAYOUT_TABLE", "dbo.layout_selections"))
    parser.add_argument("--solution-table", default=env("SQLSERVER_SOLUTION_TABLE", "dbo.layout_solutions"))
    parser.add_argument("--skip-users", action="store_true")
    parser.add_argument("--skip-layouts", action="store_true")
    parser.add_argument("--skip-products", action="store_true")
    args = parser.parse_args()

    print(f"[mysql] create database if missing: {args.database}")
    create_mysql_database(args.database)
    os.environ["DATABASE_URL"] = mysql_database_url(args.database)

    from app import create_app
    from app.infra.db import db

    app = create_app("development")
    with app.app_context():
        db.create_all()
        seed_categories()

        print("[sqlserver] connect source database")
        conn = sqlserver_connection()
        try:
            if not args.skip_users:
                user_rows = optional_rows(conn, args.users_table)
                print(f"[users] migrated {upsert_users(user_rows)} rows")

            if not args.skip_layouts:
                layout_rows = optional_rows(conn, args.layout_table)
                solution_rows = optional_rows(conn, args.solution_table)
                layout_count, solution_count = upsert_layouts(layout_rows, solution_rows)
                print(f"[layouts] migrated {layout_count} selections, {solution_count} solutions")

            if not args.skip_products:
                print(f"[products] migrated {upsert_products(conn)} rows")
        finally:
            conn.close()

    print("[done] migration completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
