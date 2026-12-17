"""Error types and exception handlers for mission-critical."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


#: Error codes from §5.3, mapped to HTTP status codes
ErrorCode = str


class AppError(Exception):
    """Custom application error that generates proper error envelope responses."""

    def __init__(self, code: ErrorCode, http_status: int, message: str, headers: dict | None = None):
        self.code = code
        self.http_status = http_status
        self.message = message
        self.headers = headers or {}

    def __str__(self):
        return self.message


#: Global exception handler for AppError
def app_error_handler(request: Request, error: AppError) -> JSONResponse:
    """FastAPI exception handler for AppError.

    Returns a JSON response with the error envelope format from §5.3.
    """
    response = {
        "error": {
            "code": error.code,
            "message": error.message,
            "correlation_id": getattr(error, "correlation_id", None),
            "details": None,
        }
    }
    headers = error.headers or {}
    return JSONResponse(content=response, status_code=error.http_status, headers=headers)


#: Global exception handler for unexpected exceptions (500)
def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for unexpected exceptions (500). Returns INTERNAL_ERROR with no stack trace."""
    return JSONResponse(
        content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred", "correlation_id": None, "details": None}},
        status_code=500,
    )


#: Global exception handler for validation errors (422)
def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for Pydantic validation errors (422)."""
    return JSONResponse(
        content={"error": {"code": "VALIDATION_ERROR", "message": "Invalid input", "correlation_id": None, "details": None}},
        status_code=422,
    )


#: Global exception handler for 404 Not Found
def not_found_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for 404 Not Found."""
    return JSONResponse(
        content={"error": {"code": "NOT_FOUND", "message": "Resource not found", "correlation_id": None, "details": None}},
        status_code=404,
    )


#: Global exception handler for 403 Forbidden
def forbidden_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for 403 Forbidden."""
    return JSONResponse(
        content={"error": {"code": "FORBIDDEN", "message": "Operation not permitted", "correlation_id": None, "details": None}},
        status_code=403,
    )


#: Global exception handler for 409 SLOT_TAKEN
def slot_taken_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for 409 SLOT_TAKEN."""
    return JSONResponse(
        content={"error": {"code": "SLOT_TAKEN", "message": "Slot not open", "correlation_id": None, "details": None}},
        status_code=409,
    )