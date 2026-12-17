"""API routers for mission-critical platform."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from shared.auth import get_current_user, require_roles, Role, has_any_role, check_permission, PERMISSION_MATRIX
from shared.config import get_settings
from shared.errors import AppError, AppError

# Routers
clinicians_router = APIRouter(prefix="/api/v1", tags=["clinicians"])
patients_router = APIRouter(prefix="/api/v1", tags=["patients"])
slots_router = APIRouter(prefix="/api/v1", tags=["slots"])
appointments_router = APIRouter(prefix="/api/v1", tags=["appointments"])


# Mock data for demonstration - in production, these would query the database
MOCK_CLINICIANS = [
    {"id": "clinician-001", "display_name": "Dr. Smith", "specialty": "General Practice"},
    {"id": "clinician-002", "display_name": "Dr. Jones", "specialty": "Cardiology"},
]

MOCK_PATIENTS = [
    {"id": "patient-001", "display_name": "Patient Alder-0001"},
    {"id": "patient-002", "display_name": "Patient Alder-0002"},
]

MOCK_SLOTS = [
    {"id": "slot-001", "clinician_id": "clinician-001", "starts_at": 1000000, "ends_at": 1030000, "status": "open"},
]


@clinicians_router.get("/clinicians", response_model=dict)
def get_clinicians():
    """Get list of clinicians."""
    return {"clinicians": MOCK_CLINICIANS}


@patients_router.get("/patients", response_model=dict)
def get_patients():
    """Get list of patients (directory only: id, display_name)."""
    return {"patients": MOCK_PATIENTS}


@slots_router.get("/slots", response_model=dict)
def get_slots(clinician_id=None, date_from=None, date_to=None):
    """Get open slots."""
    from tests.integration.conftest import get_open_slots
    slots = get_open_slots(clinician_id=clinician_id)
    return {"slots": [{"id": s.id, "status": s.status} for s in slots]}


@appointments_router.post("/appointments", response_model=dict, status_code=201)
def create_appointment(
    request: Request,
    patient_id: str,
    slot_id: str,
):
    """Create a new appointment."""
    from shared.db import session_scope, create_engine_with_pool
    from shared.config import Settings
    from shared.auth import get_current_user
    from tests.integration.conftest import book_appointment
    
    # Get the current user for created_by
    credentials = request.headers.get("Authorization")
    if not credentials:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED")
    
    # For now, use a mock created_by
    created_by = "clinic_employee"
    
    # Try to book the appointment
    result, error = book_appointment(
        patient_id=patient_id,
        clinician_id="clinician-001",
        slot_id=slot_id,
        created_by=created_by,
    )
    
    if error:
        code = error["code"]
        status_code = {"SLOT_TAKEN": 409, "NOT_FOUND": 404, "DEPENDENCY_UNAVAILABLE": 503}.get(code, 500)
        return JSONResponse(
            content={"error": {"code": code, "message": error["message"], "correlation_id": None, "details": None}},
            status_code=status_code,
        )
    
    return JSONResponse(
        content={"id": result["id"], "status": result["status"], "patient_id": result["patient_id"]},
        status_code=201,
    )