"""Records service - patient record retrieval with audit logging."""

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPCredentialsParameter
from fastapi.responses import JSONResponse

from shared.auth import get_current_user, require_roles, Role, HTTPBearer
from shared.db import session_scope, create_engine_with_pool
from shared.config import get_settings, Settings
from shared.errors import AppError, AppError
from shared.logging import format_log_record

# Mock records data - in production, these would come from PostgreSQL
MOCK_RECORDS = {
    "patient-001": {
        "id": "patient-001",
        "summary": "Patient Alder-0001 - Routine checkup",
        "conditions": ["Condition-A"],
    },
    "patient-002": {
        "id": "patient-002",
        "summary": "Patient Alder-0002 - Hypertension management",
        "conditions": ["Condition-B", "Diabetes"],
    },
}

app = FastAPI(
    title="Records Service",
    version="0.1.0",
    description="Patient record retrieval service",
)


def get_db_session():
    """Get a database session."""
    settings = get_settings()
    engine = create_engine_with_pool(settings)
    return session_scope(settings)


@app.get("/records/{patient_id}", response_model=dict)
def get_record(patient_id: str, request: Request):
    """Get a patient's record.
    
    Order of operations:
    1. Verify JWT token
    2. Authorize role (nurse/physician only - receptionist and ops_admin denied)
    3. Write audit row first and commit
    4. Read record
    5. Return record data
    
    Returns:
        - 200 with record data on success
        - 403 with DENIED if role not allowed
        - 404 with NOT_FOUND if patient not found
        - 503 with DEPENDENCY_UNAVAILABLE if audit insert fails
    """
    # Step 1: Verify JWT token
    credentials = request.headers.get("Authorization")
    if not credentials:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED")
    
    # Parse the bearer token
    try:
        from shared.auth import verify_token
        token = credentials.credentials if hasattr(credentials, 'credentials') else credentials
        payload = verify_token(token)
        user_id = payload.get("sub", "")
        user_role = payload.get("role", "receptionist")
    except Exception:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED")
    
    # Step 2: Authorize role - only nurse and physician can read records
    if user_role not in [Role.NURSE, Role.PHYSICIAN]:
        # Write audit event for denied access
        try:
            with session_scope() as session:
                audit_event = models.AuditEvent(
                    occurred_at=None,  # will be set by session_scope
                    entity_type="record_access",
                    entity_id=patient_id,
                    from_state=None,
                    to_state="denied",
                    actor=user_id,
                    correlation_id=request.headers.get("X-Correlation-ID", ""),
                    detail=None,
                )
                session.add(audit_event)
        except Exception:
            # If audit insert fails, fail closed
            raise AppError("DEPENDENCY_UNAVAILABLE", 503, "Database error")
        
        raise HTTPException(status_code=403, detail="FORBIDDEN")
    
    # Step 3: Write audit row first and commit
    try:
        with session_scope() as session:
            audit_event = models.AuditEvent(
                occurred_at=None,
                entity_type="record_access",
                entity_id=patient_id,
                from_state=None,
                to_state="allowed",
                actor=user_id,
                correlation_id=request.headers.get("X-Correlation-ID", ""),
                detail=None,
            )
            session.add(audit_event)
            session.flush()  # Commit the audit event first
    except Exception:
        # If audit insert fails, fail closed - no record data returned
        raise AppError("DEPENDENCY_UNAVAILABLE", 503, "Database error")
    
    # Step 4: Read record
    record = MOCK_RECORDS.get(patient_id)
    
    if record is None:
        # Unknown patient - audit not_found then 404
        try:
            with session_scope() as session:
                audit_event = models.AuditEvent(
                    occurred_at=None,
                    entity_type="record_access",
                    entity_id=patient_id,
                    from_state=None,
                    to_state="not_found",
                    actor=user_id,
                    correlation_id=request.headers.get("X-Correlation-ID", ""),
                    detail=None,
                )
                session.add(audit_event)
        except Exception:
            pass  # Fail closed
        
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    
    # Step 5: Return record data
    record_data = {
        "id": record["id"],
        "summary": record["summary"],
        "conditions": record.get("conditions", []),
    }
    
    # Include correlation_id in response header
    response = JSONResponse(content={"record": record_data})
    response.headers["X-Correlation-ID"] = request.headers.get("X-Correlation-ID", "")
    
    return response


@app.get("/healthz")
async def healthz():
    """Liveness check - performs no I/O."""
    return {"status": "alive"}


@app.get("/readyz")
async def readyz():
    """Readiness check."""
    return {"status": "ready"}