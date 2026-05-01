from typing import Optional

from flask import Flask

from .responses import error_response


class AppError(Exception):
    status_code = 400
    code = "APP_ERROR"

    def __init__(self, message: str, status_code: Optional[int] = None, code: Optional[str] = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class ValidationError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        return error_response(error.message, code=error.code, status_code=error.status_code)

    @app.errorhandler(404)
    def handle_404(_error):
        return error_response("resource not found", code="NOT_FOUND", status_code=404)

    @app.errorhandler(500)
    def handle_500(_error):
        return error_response("internal server error", code="INTERNAL_ERROR", status_code=500)
