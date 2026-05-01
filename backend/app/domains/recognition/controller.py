from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, redirect, render_template, request, send_file, session, url_for

from ...common.errors import AppError
from ...common.responses import success_response
from .service import RecognitionService


recognition_bp = Blueprint("recognition", __name__)


SCENE_ROUTE_MAP = {
    "bathroom": "recognition.bathroom_page",
    "bedroom": "recognition.bedroom_page",
    "kitchen": "recognition.kitchen_page",
}
LOW_CONFIDENCE_THRESHOLD = 0.60


def _collect_image_files():
    if "image" in request.files:
        return [request.files["image"]]
    return [file for key, file in request.files.items() if key.startswith("image")]


def _build_result_payload(result, service: RecognitionService) -> dict:
    redirect_endpoint = SCENE_ROUTE_MAP.get(result.predicted_label)
    redirect_url = url_for(redirect_endpoint) if redirect_endpoint else None
    image_url = url_for("recognition.get_temp_image", token=result.token)
    is_low_confidence = result.confidence < LOW_CONFIDENCE_THRESHOLD
    return {
        "success": True,
        "token": result.token,
        "category": result.predicted_label,
        "confidence": result.confidence,
        "is_low_confidence": is_low_confidence,
        "message": "recognition confidence is low" if is_low_confidence else "recognition completed",
        "redirect_url": redirect_url,
        "image_path": image_url,
        "recognition_session_id": service.get_session(result.token).id,
    }


@recognition_bp.post("/api/v1/recognitions")
def create_recognition():
    service = RecognitionService()
    result = service.recognize(request.files.get("image"))
    payload = _build_result_payload(result, service)
    session["recognition_results"] = [payload]
    session.modified = True
    return success_response(payload, message="recognition completed", status_code=201)


@recognition_bp.route("/recognize", methods=["GET", "POST"])
def recognize_legacy_redirect():
    if request.method == "POST":
        return recognize_legacy_api()
    return redirect(url_for("recognition.create_recognition"))


@recognition_bp.post("/api/recognize")
def recognize_legacy_api():
    try:
        image_files = [file for file in _collect_image_files() if file and file.filename]
        if not image_files:
            return jsonify({"success": False, "error": "no image uploaded"}), 400

        service = RecognitionService()
        results = []
        session_ids = []
        tokens = []
        for image_file in image_files:
            result = service.recognize(image_file)
            payload = _build_result_payload(result, service)
            results.append(payload)
            session_ids.append(payload["recognition_session_id"])
            tokens.append(payload["token"])

        session["recognition_results"] = results
        session.modified = True

        categories = {item["category"] for item in results}
        redirect_url = url_for("recognition.recognition_results_page")
        if len(categories) == 1:
            only_category = next(iter(categories))
            endpoint = SCENE_ROUTE_MAP.get(only_category)
            if endpoint:
                redirect_url = url_for(
                    endpoint,
                    recognition_tokens=",".join(tokens),
                    recognition_ids=",".join(map(str, session_ids)),
                )

        return jsonify(
            {
                "success": True,
                "results": results,
                "recognition_record_ids": session_ids,
                "redirect_url": redirect_url,
            }
        )
    except AppError as error:
        return jsonify({"success": False, "error": error.message, "code": error.code}), error.status_code
    except Exception as error:
        return jsonify({"success": False, "error": f"recognition failed: {error}", "code": "RECOGNITION_INTERNAL_ERROR"}), 500


@recognition_bp.get("/api/v1/recognitions/<token>/image")
def get_temp_image(token: str):
    service = RecognitionService()
    recognition_session = service.get_session(token)
    image_path = Path(recognition_session.temp_image_path)
    return send_file(image_path, mimetype=recognition_session.mime_type)


@recognition_bp.get("/recognition-results")
def recognition_results_page():
    results = session.get("recognition_results", [])
    return render_template("recognition_results.html", results=results)


@recognition_bp.get("/api/recognition-records")
def list_recognition_records():
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 10))
    data = RecognitionService().list_records(page=page, per_page=per_page)
    return jsonify({"success": True, **data})


@recognition_bp.get("/api/recognition-records/<int:record_id>")
def get_recognition_record(record_id: int):
    return jsonify({"success": True, "record": RecognitionService().get_record(record_id)})


@recognition_bp.delete("/api/recognition-records/<int:record_id>")
def delete_recognition_record(record_id: int):
    RecognitionService().delete_record(record_id)
    return jsonify({"success": True, "message": "recognition record deleted"})


@recognition_bp.post("/api/recognition-records/batch-delete")
def batch_delete_recognition_records():
    payload = request.get_json(silent=True) or {}
    deleted_count = RecognitionService().batch_delete(payload.get("record_ids", []))
    return jsonify({"success": True, "deleted_count": deleted_count})


@recognition_bp.get("/bathroom")
def bathroom_page():
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True, "category": "bathroom", "message": "bathroom page loaded"})
    return render_template("bathroom.html")


@recognition_bp.get("/bedroom")
def bedroom_page():
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True, "category": "bedroom", "message": "bedroom page loaded"})
    return render_template("bedroom.html")


@recognition_bp.get("/kitchen")
def kitchen_page():
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"success": True, "category": "kitchen", "message": "kitchen page loaded"})
    return render_template("kitchen.html")
