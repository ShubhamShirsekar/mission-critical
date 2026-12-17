"""Authentication and authorization for mission-critical."""

import jwt
from datetime import datetime, timedelta, timezone
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from shared.config import get_settings

# JWT settings
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 8


def create_access_token(subject: str, expires_hours: int = ACCESS_TOKEN_EXPIRE_HOURS) -> str:
    """Create a JWT access token."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(hours=expires_hours)
    to_encode = {"sub": subject, "exp": expire, "iat": datetime.now(timezone.utc)}
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> dict:
    """Verify a JWT token and return its payload."""
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED: Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED: Invalid token")


# Bearer token dependency
security = HTTPBearer(auto_error=False)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Get the current user from a JWT bearer token."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED: Missing token")
    
    token = credentials.credentials
    payload = verify_token(token)
    
    # Get the subject (user identifier)
    user_id: str = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="UNAUTHENTICATED: Token missing subject")
    
    return {"id": user_id, "role": payload.get("role", "receptionist")}


# Role-based access control
def require_roles(*allowed_roles: str):
    """Dependency that checks if the current user has one of the allowed roles."""
    def dependency(current_user: dict = Depends(get_current_user)):
        if current_user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="FORBIDDEN: Insufficient role")
        return current_user
    return dependency


# Principal type for role checking
class Principal:
    """Role principal for authorization checks."""
    
    def __init__(self, role: str, user_id: str):
        self.role = role
        self.user_id = user_id
    
    def can(self, allowed_roles: list) -> bool:
        """Check if the principal has one of the allowed roles."""
        return self.role in allowed_roles


# Permission matrix from §5.1
PERMISSION_MATRIX = {
    "receptionist": {
        "list_clinicians_slots_patients": True,
        "book_reschedule_cancel_appointments": True,
        "read_patient_record": False,
        "submit_prescription": False,
        "view_prescription_status": False,
        "ops_endpoints": False,
    },
    "nurse": {
        "list_clinicians_slots_patients": True,
        "book_reschedule_cancel_appointments": False,
        "read_patient_record": True,
        "submit_prescription": False,
        "view_prescription_status": True,
        "ops_endpoints": False,
    },
    "physician": {
        "list_clinicians_slots_patients": True,
        "book_reschedule_cancel_appointments": True,
        "read_patient_record": True,
        "submit_prescription": True,
        "view_prescription_status": True,
        "ops_endpoints": False,
    },
    "ops_admin": {
        "list_clinicians_slots_patients": True,
        "book_reschedule_cancel_appointments": False,
        "read_patient_record": False,
        "submit_prescription": False,
        "view_prescription_status": True,
        "ops_endpoints": True,
    },
}


def check_permission(role: str, capability: str) -> bool:
    """Check if a role has a specific capability."""
    return PERMISSION_MATRIX.get(role, {}).get(capability, False)


# Role constants
class Role:
    RECEPTIONIST = "receptionist"
    NURSE = "nurse"
    PHYSICIAN = "physician"
    OPS_ADMIN = "ops_admin"


# Role list for iteration
ROLE_CHOICES = [Role.RECEPTIONIST, Role.NURSE, Role.PHYSICIAN, Role.OPS_ADMIN]


def has_any_role(user_role: str, allowed_roles: list) -> bool:
    """Check if a user role is in the allowed roles list."""
    return user_role in allowed_roles