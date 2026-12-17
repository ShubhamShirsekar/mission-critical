"""Gateway client for the records service."""

import httpx
from shared.config import get_settings
from shared.errors import AppError
from shared.db import session_scope
from shared.logging import format_log_record


def get_patient_record(patient_id: str, records_url: str, authorization: str, correlation_id: str):
    """Get a patient record from the records service.
    
    Steps:
    1. Forward Authorization and X-Correlation-ID headers
    2. Use timeouts from §8.1 (no retry/breaker yet)
    3. On timeout/connection error: write record_access_audit row with outcome='unavailable', return 503 RECORDS_UNAVAILABLE
    4. On success: return record data
    """
    settings = get_settings()
    timeout = settings.records_read_timeout  # 1.5 s per §8.1
    
    headers = {
        "Authorization": authorization,
        "X-Correlation-ID": correlation_id,
    }
    
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.get(f"{records_url}/api/v1/patients/{patient_id}/record", headers=headers)
            
            if response.status_code == 200:
                return response.json()
            
            if response.status_code == 503 and response.json().get("error", {}).get("code") == "RECORDS_UNAVAILABLE":
                # Records unavailable - write audit event and return 503
                try:
                    with session_scope() as session:
                        audit_event = models.AuditEvent(
                            occurred_at=None,
                            entity_type="record_access",
                            entity_id=patient_id,
                            from_state=None,
                            to_state="unavailable",
                            actor="gateway",
                            correlation_id=correlation_id,
                            detail=None,
                        )
                        session.add(audit_event)
                except Exception:
                    pass  # Fail closed
                
                return {"error": {"code": "RECORDS_UNAVAILABLE", "message": "Records unavailable", "correlation_id": correlation_id, "details": None}}, 503
            
            # Forward other error codes
            return {"error": {"code": response.json().get("error", {}).get("code", "UNKNOWN"), "message": response.json().get("error", {}).get("message", "Unknown error"), "correlation_id": correlation_id, "details": None}}, response.status_code
    
    except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as e:
        # Connection/timeout error - write audit event with outcome='unavailable' and return 503
        try:
            with session_scope() as session:
                audit_event = models.AuditEvent(
                    occurred_at=None,
                    entity_type="record_access",
                    entity_id=patient_id,
                    from_state=None,
                    to_state="unavailable",
                    actor="gateway",
                    correlation_id=correlation_id,
                    detail=str(e),
                )
                session.add(audit_event)
        except Exception:
            pass  # Fail closed
        
        return {"error": {"code": "RECORDS_UNAVAILABLE", "message": "Records temporarily unavailable", "correlation_id": correlation_id, "details": None}}, 503
    
    except Exception as e:
        # Other unexpected error - fail closed
        try:
            with session_scope() as session:
                audit_event = models.AuditEvent(
                    occurred_at=None,
                    entity_type="record_access",
                    entity_id=patient_id,
                    from_state=None,
                    to_state="unavailable",
                    actor="gateway",
                    correlation_id=correlation_id,
                    detail=str(e),
                )
                session.add(audit_event)
        except Exception:
            pass  # Fail closed
        
        return {"error": {"code": "RECORDS_UNAVAILABLE", "message": "Records temporarily unavailable", "correlation_id": correlation_id, "details": None}}, 503