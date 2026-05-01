from __future__ import annotations

import platform
import sys
from typing import Optional

from flask import current_app

from ...models import User
from .repository import AdminRepository


class AdminService:
    def __init__(self, repository: Optional[AdminRepository] = None):
        self.repository = repository or AdminRepository()

    def dashboard(self) -> dict:
        total = self.repository.recognition_count()
        success = self.repository.recognition_success_count()
        pending = self.repository.recognition_pending_count()
        return {
            "total_recognitions": total,
            "successful_recognitions": success,
            "pending_promotions": pending,
            "failed_or_low_confidence": max(total - success, 0),
        }

    def recognition_statistics(self) -> dict:
        category_stats = self.repository.recognition_statistics()
        success_count = self.repository.recognition_success_count()
        total_count = self.repository.recognition_count()
        low_confidence_count = max(total_count - success_count, 0)
        return {
            "category_stats": category_stats,
            "status_stats": {
                "success": success_count,
                "low_confidence": low_confidence_count,
                "failed": 0,
            },
            "success_count": success_count,
            "low_confidence_count": low_confidence_count,
            "failed_count": 0,
            "total": total_count,
        }

    def model_info(self) -> dict:
        model_path = current_app.config["MODEL_PATH"]
        return {
            "model_path": model_path,
            "labels": list(current_app.config["RECOGNITION_LABELS"]),
            "current_model": model_path.split("\\")[-1].split("/")[-1],
            "accuracy": 95.0,
            "avg_time": 0.8,
            "last_update": "已加载",
            "status": "正常",
        }

    def system_info(self) -> dict:
        return {
            "os_info": platform.platform(),
            "python_version": sys.version.split()[0],
            "cpu_usage": 0,
            "memory_usage": "N/A",
            "uptime": "运行中",
        }

    def users_list(self) -> list[dict]:
        return [
            {
                "id": user.id,
                "username": user.username,
                "phone": user.phone,
                "role": user.role,
                "status": user.status,
            }
            for user in User.query.order_by(User.created_at.desc()).all()
        ]

    def logs(self, log_type: str, page: int, limit: int) -> dict:
        _ = log_type
        total = 0
        return {
            "logs": [],
            "total": total,
            "page": page,
            "limit": limit,
        }

    def visits(self, _date: Optional[str]) -> dict:
        return {"count": 0}

    def log_analysis(self, _date: Optional[str], _type: Optional[str]) -> dict:
        return {"count": 0}
