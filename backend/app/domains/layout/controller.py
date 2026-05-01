from __future__ import annotations

from typing import Optional

from flask import Blueprint, jsonify, render_template, request

from ...infra.db import db
from ...models import LayoutSelection, LayoutSolution, RecognitionSession
from .service import LayoutService


layout_bp = Blueprint("layout", __name__)

_BLUEPRINT_PLACEHOLDER = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600'>"
    "<rect width='100%' height='100%' fill='%23eef2ff'/>"
    "<rect x='120' y='110' width='560' height='380' fill='none' stroke='%234f46e5' stroke-width='8'/>"
    "<text x='400' y='310' text-anchor='middle' font-size='36' fill='%23334155'>Blueprint</text>"
    "</svg>"
)
_RENDER_PLACEHOLDER = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='800' height='600'>"
    "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0%' stop-color='%23dbeafe'/><stop offset='100%' stop-color='%23bfdbfe'/>"
    "</linearGradient></defs>"
    "<rect width='100%' height='100%' fill='url(%23g)'/>"
    "<rect x='130' y='150' width='540' height='300' rx='28' fill='%23ffffff' stroke='%2393c5fd' stroke-width='6'/>"
    "<text x='400' y='320' text-anchor='middle' font-size='34' fill='%231e3a8a'>3D Preview</text>"
    "</svg>"
)


def _serialize_layout(layout: LayoutSelection) -> dict:
    payload = LayoutService()._to_dict(layout)
    payload["room_length"] = payload.get("room_length") or 4.2
    payload["room_width"] = payload.get("room_width") or 3.6
    payload["room_height"] = payload.get("room_height") or 2.8
    return payload


def _serialize_solution(solution: LayoutSolution, layout: Optional[LayoutSelection]) -> dict:
    return {
        "id": solution.id,
        "layout_id": solution.layout_id,
        "title": solution.title,
        "name": solution.title,
        "description": solution.description,
        "render_image_url": solution.render_image_url or _RENDER_PLACEHOLDER,
        "blueprint_url": solution.blueprint_url or _BLUEPRINT_PLACEHOLDER,
        "models_url": solution.models_url or "",
        "price": solution.price or 0.0,
        "layout": _serialize_layout(layout) if layout else None,
    }


def _build_default_solutions(layout: Optional[LayoutSelection]) -> list[dict]:
    room_type = (layout.recognition_type if layout else "space") or "space"
    layout_id = layout.id if layout else 0
    dimensions = _serialize_layout(layout) if layout else {
        "room_length": 4.2,
        "room_width": 3.6,
        "room_height": 2.8,
    }
    titles = [
        f"{room_type} 基础适老方案",
        f"{room_type} 舒适升级方案",
        f"{room_type} 安全优先方案",
    ]
    descriptions = [
        "兼顾基础功能、通行安全和常用设备布局。",
        "在基础适老化上强化舒适度与储物设计。",
        "优先处理高频风险点，适合快速落地改造。",
    ]
    defaults = []
    for idx, (title, description) in enumerate(zip(titles, descriptions), start=1):
        defaults.append(
            {
                "id": layout_id * 100 + idx if layout_id else idx,
                "layout_id": layout_id,
                "title": title,
                "name": title,
                "description": description,
                "render_image_url": _RENDER_PLACEHOLDER,
                "blueprint_url": _BLUEPRINT_PLACEHOLDER,
                "models_url": "",
                "price": 5999.0 + idx * 2000,
                "layout": dimensions,
            }
        )
    return defaults


def _get_layout_solutions(layout_id: int) -> tuple[Optional[LayoutSelection], list[dict]]:
    layout = LayoutSelection.query.get(layout_id)
    db_solutions = LayoutSolution.query.filter_by(layout_id=layout_id).order_by(LayoutSolution.id.asc()).all()
    if db_solutions:
        return layout, [_serialize_solution(item, layout) for item in db_solutions]
    return layout, _build_default_solutions(layout)


def _find_solution(solution_id: int) -> Optional[dict]:
    solution = LayoutSolution.query.get(solution_id)
    if solution is not None:
        layout = LayoutSelection.query.get(solution.layout_id)
        return _serialize_solution(solution, layout)

    if solution_id >= 100:
        layout_id, slot = divmod(solution_id, 100)
        if layout_id > 0 and slot in {1, 2, 3}:
            layout = LayoutSelection.query.get(layout_id)
            if layout is not None:
                for item in _build_default_solutions(layout):
                    if item["id"] == solution_id:
                        return item

    if 1 <= solution_id <= 3:
        for item in _build_default_solutions(None):
            if item["id"] == solution_id:
                return item

    recent_layouts = LayoutSelection.query.order_by(LayoutSelection.id.desc()).limit(200).all()
    for layout in recent_layouts:
        for item in _build_default_solutions(layout):
            if item["id"] == solution_id:
                return item
    return None


@layout_bp.post("/api/layout-selections")
def create_layout():
    layout = LayoutService().create(request.get_json(silent=True) or {})
    return jsonify(
        {
            "success": True,
            "layout": layout,
            "layout_id": layout.get("id"),
            "message": "layout selection saved",
        }
    )


@layout_bp.get("/api/layout-selections/<int:layout_id>")
def get_layout(layout_id: int):
    return jsonify({"success": True, "layout": LayoutService().get(layout_id)})


@layout_bp.put("/api/layout-selections/<int:layout_id>")
def update_layout(layout_id: int):
    return jsonify({"success": True, "layout": LayoutService().update(layout_id, request.get_json(silent=True) or {})})


@layout_bp.post("/api/layout-selections/convert-to-order/<int:layout_id>")
def convert_layout(layout_id: int):
    return jsonify({"success": True, "layout": LayoutService().convert_to_order(layout_id)})


@layout_bp.get("/api/layout-selections/by-user")
def layouts_by_user():
    user_id = request.args.get("user_id")
    return jsonify({"success": True, "layouts": LayoutService().by_user(int(user_id) if user_id else None)})


@layout_bp.get("/api/layout-solutions/<int:layout_id>")
def api_layout_solutions(layout_id: int):
    layout, solutions = _get_layout_solutions(layout_id)
    return jsonify({"success": True, "layout": _serialize_layout(layout) if layout else None, "solutions": solutions})


@layout_bp.get("/layout-solutions-view/<int:layout_id>")
def layout_solutions_view(layout_id: int):
    layout, solutions = _get_layout_solutions(layout_id)
    return render_template(
        "layout_solutions.html",
        layout_id=layout_id,
        roomType=request.args.get("roomType"),
        inIframe=request.args.get("inIframe"),
        selected_solution_id=None,
        solutions=solutions,
        error_message=None if solutions else "当前没有可用方案",
        layout=_serialize_layout(layout) if layout else None,
    )


@layout_bp.get("/api/solution/<int:solution_id>")
def api_solution_detail(solution_id: int):
    solution = _find_solution(solution_id)
    if solution is None:
        return jsonify({"success": False, "error": "solution not found"}), 404
    return jsonify({"success": True, "solution": solution})


@layout_bp.get("/api/solution_details/<int:solution_id>")
def api_solution_details_alias(solution_id: int):
    return api_solution_detail(solution_id)


@layout_bp.post("/api/solution-details-batch")
def api_solution_details_batch():
    payload = request.get_json(silent=True) or {}
    details = {}
    for raw_id in payload.get("solution_ids", []):
        try:
            solution_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        solution = _find_solution(solution_id)
        if solution is not None:
            details[str(solution_id)] = solution
    return jsonify({"success": True, "details": details})


@layout_bp.get("/solution-detail/<int:solution_id>")
def solution_detail_page(solution_id: int):
    solution = _find_solution(solution_id)
    if solution is None:
        return render_template("solution_detail.html", solution={"id": solution_id, "description": "方案不存在", "price": 0.0}, blueprint_url=_BLUEPRINT_PLACEHOLDER, render_image_url=_RENDER_PLACEHOLDER)
    return render_template(
        "solution_detail.html",
        solution=solution,
        blueprint_url=solution["blueprint_url"],
        render_image_url=solution["render_image_url"],
    )


@layout_bp.get("/api/recent-images")
def recent_images():
    sessions = RecognitionSession.query.order_by(RecognitionSession.created_at.desc()).limit(6).all()
    images = []
    for recognition_session in sessions:
        if recognition_session.token:
            images.append({"file_path": f"/api/v1/recognitions/{recognition_session.token}/image"})
    return jsonify({"success": True, "images": images})


@layout_bp.get("/api/admin/layout-selections")
def admin_layout_selections():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    pagination = LayoutSelection.query.order_by(LayoutSelection.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    items = []
    for layout in pagination.items:
        item = _serialize_layout(layout)
        item["user_name"] = "未命名用户"
        item["create_time"] = layout.created_at.strftime("%Y-%m-%d %H:%M:%S") if layout.created_at else None
        item["solutions"] = [solution for solution in _get_layout_solutions(layout.id)[1]]
        items.append(item)
    return jsonify({"success": True, "data": {"items": items, "total": pagination.total, "page": page, "per_page": per_page}})


@layout_bp.post("/api/admin/create-layout-solution")
def admin_create_layout_solution():
    payload = request.get_json(silent=True) or {}
    layout_id = int(payload.get("layout_id", 0))
    solution = LayoutSolution(
        layout_id=layout_id,
        title=payload.get("title") or "新方案",
        description=payload.get("description") or "暂无描述",
        render_image_url=payload.get("render_image_url") or _RENDER_PLACEHOLDER,
        blueprint_url=payload.get("blueprint_url") or _BLUEPRINT_PLACEHOLDER,
        models_url=payload.get("models_url") or "",
        price=float(payload.get("price") or 0.0),
    )
    db.session.add(solution)
    db.session.commit()
    layout = LayoutSelection.query.get(layout_id)
    return jsonify({"success": True, "solution": _serialize_solution(solution, layout)})


@layout_bp.post("/api/admin/generate-layout-solutions/<int:layout_id>")
def admin_generate_layout_solutions(layout_id: int):
    layout = LayoutSelection.query.get(layout_id)
    generated = []
    for item in _build_default_solutions(layout):
        solution = LayoutSolution(
            layout_id=layout_id,
            title=item["title"],
            description=item["description"],
            render_image_url=item["render_image_url"],
            blueprint_url=item["blueprint_url"],
            models_url=item["models_url"],
            price=item["price"],
        )
        db.session.add(solution)
        generated.append(solution)
    db.session.commit()
    return jsonify({"success": True, "solutions": [_serialize_solution(item, layout) for item in generated]})
