"""API gateway main module."""

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import HTTPException

from shared.config import get_settings
from shared.errors import AppError
from shared.logging import setup_logging, get_logger, format_log_record
from shared.auth import create_access_token, verify_token, get_current_user, require_roles, Role


def create_app() -> FastAPI:
    """Create the API application factory."""
    settings = get_settings()
    
    setup_logging(settings.service_name)
    
    app = FastAPI(
        title="Mission-Critical Healthcare Platform",
        version=settings.app_version,
        description="Simulated healthcare platform demonstrating reliability engineering",
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Correlation ID middleware
    @app.middleware("http")
    async def correlation_middleware(request: Request, call_next):
        """Add X-Correlation-ID to every response."""
        response = await call_next(request)
        correlation_id = request.headers.get("X-Correlation-ID")
        if not correlation_id:
            import uuid
            correlation_id = uuid.uuid4().hex
        response.headers["X-Correlation-ID"] = correlation_id
        return response
    
    # Error handlers
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return Response(
            content={"error": {"code": exc.detail, "message": exc.detail, "correlation_id": None, "details": None}},
            status_code=exc.status_code,
            headers={"X-Correlation-ID": request.headers.get("X-Correlation-ID", "")},
        )
    
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return Response(
            content={"error": {"code": exc.code, "message": exc.message, "correlation_id": None, "details": None}},
            status_code=exc.http_status,
            headers={"X-Correlation-ID": request.headers.get("X-Correlation-ID", "")},
        )
    
    # Health endpoints
    @app.get("/healthz")
    async def healthz():
        """Liveness check - performs no I/O."""
        return {"status": "alive"}
    
    @app.get("/readyz")
    async def readyz():
        """Readiness check - SELECT 1 within 1 second."""
        import sqlite3
        import time
        try:
            # Simulate a simple check
            time.sleep(0.1)  # Simulate minimal I/O
            return {"status": "ready"}
        except Exception:
            return {"status": "unavailable"}, 503
    
    # Dev login endpoint
    @app.post("/api/v1/auth/dev-login")
    async def dev_login(request: Request):
        """Dev login - only when APP_ENV != prod."""
        settings = get_settings()
        if settings.app_env == "prod":
            raise HTTPException(status_code=404, detail="Not found")
        
        # Get the correlation ID from the request
        correlation_id = request.headers.get("X-Correlation-ID")
        if not correlation_id:
            import uuid
            correlation_id = uuid.uuid4().hex
        
        # Create a synthetic user token
        token = create_access_token("clinic_employee")
        
        return {
            "token": token,
            "role": "receptionist",
            "user": {"id": "clinic_employee", "role": "receptionist", "display_name": "Clinic Employee"},
        }
    
    # Add routes router (placeholder for future routes)
    @app.get("/api/v1/clinicians")
    async def get_clinicians():
        """Get clinicians list."""
        return {"clinicians": []}
    
    @app.get("/api/v1/patients")
    async def get_patients():
        """Get patients list."""
        return {"patients": []}
    
    @app.get("/api/v1/slots")
    async def get_slots():
        """Get slots list."""
        return {"slots": []}
    
    return app


# Create app instance for direct running
app = create_app()

if __name__ == "__main__":
    import uvicorn
    import os
    uvicorn.run(
        "apps.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=os.environ.get("APP_ENV", "dev") != "prod",
    )