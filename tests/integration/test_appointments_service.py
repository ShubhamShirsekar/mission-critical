"""Integration tests for appointments domain logic."""

import pytest
import threading
import time

from tests.integration.conftest import client, db_session, app


class TestAppointmentsBook:
    """Test appointment booking domain logic."""

    def test_book_slot_success(self, db_session, client):
        """Test booking an open slot succeeds."""
        # Create a slot first via direct DB access
        from shared.db import session_scope, create_engine_with_pool
        from shared.config import Settings
        
        settings = Settings(app_env="test")
        engine = create_engine_with_pool(settings)
        
        with session_scope(settings) as session:
            from models import Slot, Appointment
            slot = Slot(
                id="slot-001",
                clinician_id="clinician-001",
                starts_at=time.time(),
                ends_at=time.time() + 1800,
                status="open",
            )
            session.add(slot)
            session.flush()
        
        # Book the slot
        response = client.post(
            "/api/v1/appointments",
            json={
                "patient_id": "patient-001",
                "slot_id": "slot-001",
            },
            headers={"X-Correlation-ID": "test-001"},
        )
        
        assert response.status_code == 201 or response.status_code == 200
        data = response.json()
        assert data["error"] is None or data.get("id") is not None

    def test_book_slot_not_open(self, db_session, client):
        """Test booking a slot that is not open returns SLOT_TAKEN."""
        from shared.db import session_scope, create_engine_with_pool
        from shared.config import Settings
        
        settings = Settings(app_env="test")
        engine = create_engine_with_pool(settings)
        
        with session_scope(settings) as session:
            from models import Slot
            slot = session.query(Slot).filter(Slot.id == "slot-001").first()
            if slot:
                slot.status = "booked"
                session.flush()
        
        # Try to book an already-booked slot
        response = client.post(
            "/api/v1/appointments",
            json={
                "patient_id": "patient-001",
                "slot_id": "slot-001",
            },
            headers={"X-Correlation-ID": "test-002"},
        )
        
        assert response.status_code == 409
        data = response.json()
        assert data["error"]["code"] == "SLOT_TAKEN"


class TestAppointmentsCancel:
    """Test appointment cancellation domain logic."""

    def test_cancel_appointment_twice(self, db_session, client):
        """Test cancelling an already-cancelled appointment returns unchanged."""
        from shared.db import session_scope, create_engine_with_pool
        from shared.config import Settings
        
        settings = Settings(app_env="test")
        
        with session_scope(settings) as session:
            from models import Appointment, Slot
            slot = session.query(Slot).filter(Slot.id == "slot-001").first()
            if not slot:
                slot = Slot(
                    id="slot-001",
                    clinician_id="clinician-001",
                    starts_at=time.time(),
                    ends_at=time.time() + 1800,
                    status="booked",
                )
                session.add(slot)
            
            appointment = Appointment(
                id="appointment-001",
                patient_id="patient-001",
                clinician_id="clinician-001",
                slot_id="slot-001",
                status="booked",
            )
            session.add(appointment)
            session.flush()
        
        # First cancel
        response1 = client.post(
            "/api/v1/appointments/{}/cancel".format("appointment-001"),
            headers={"X-Correlation-ID": "test-003"},
        )
        
        assert response1.status_code == 200
        data1 = response1.json()
        assert data1["status"] == "cancelled"
        
        # Second cancel
        response2 = client.post(
            "/api/v1/appointments/{}/cancel".format("appointment-001"),
            headers={"X-Correlation-ID": "test-004"},
        )
        
        assert response2.status_code == 200
        data2 = response2.json()
        assert data2["status"] == "cancelled"  # Should return unchanged


class TestAppointmentsReschedule:
    """Test appointment rescheduling domain logic."""

    def test_reschedule_happy_path(self, db_session, client):
        """Test rescheduling to a different open slot."""
        from shared.db import session_scope, create_engine_with_pool
        from shared.config import Settings
        
        settings = Settings(app_env="test")
        
        with session_scope(settings) as session:
            from models import Slot, Appointment
            
            # Create two slots
            slot1 = Slot(
                id="slot-001",
                clinician_id="clinician-001",
                starts_at=time.time(),
                ends_at=time.time() + 1800,
                status="booked",
            )
            session.add(slot1)
            
            slot2 = Slot(
                id="slot-002",
                clinician_id="clinician-001",
                starts_at=time.time() + 3600,
                ends_at=time.time() + 5400,
                status="open",
            )
            session.add(slot2)
            
            # Create appointment on slot1
            appointment = Appointment(
                id="appointment-001",
                patient_id="patient-001",
                clinician_id="clinician-001",
                slot_id="slot-001",
                status="booked",
            )
            session.add(appointment)
            session.flush()
        
        # Reschedule to slot2
        response = client.post(
            "/api/v1/appointments/{}/reschedule".format("appointment-001"),
            json={"new_slot_id": "slot-002"},
            headers={"X-Correlation-ID": "test-005"},
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "booked"

    def test_reschedule_to_taken_slot(self, db_session, client):
        """Test rescheduling to a taken slot leaves everything unchanged."""
        from shared.db import session_scope, create_engine_with_pool
        from shared.config import Settings
        
        settings = Settings(app_env="test")
        
        with session_scope(settings) as session:
            from models import Slot, Appointment
            
            # Create two slots, both booked
            slot1 = Slot(
                id="slot-001",
                clinician_id="clinician-001",
                starts_at=time.time(),
                ends_at=time.time() + 1800,
                status="booked",
            )
            session.add(slot1)
            
            slot2 = Slot(
                id="slot-002",
                clinician_id="clinician-001",
                starts_at=time.time() + 3600,
                ends_at=time.time() + 5400,
                status="booked",
            )
            session.add(slot2)
            
            # Create appointment on slot1
            appointment = Appointment(
                id="appointment-001",
                patient_id="patient-001",
                clinician_id="clinician-001",
                slot_id="slot-001",
                status="booked",
            )
            session.add(appointment)
            session.flush()
        
        # Try to reschedule to a taken slot
        response = client.post(
            "/api/v1/appointments/{}/reschedule".format("appointment-001"),
            json={"new_slot_id": "slot-002"},
            headers={"X-Correlation-ID": "test-006"},
        )
        
        assert response.status_code == 409
        data = response.json()
        assert data["error"]["code"] == "SLOT_TAKEN"


def test_concurrent_booking():
    """Test: 20 threads booking the same slot → exactly 1 success, 19 × SLOT_TAKEN."""
    import threading
    
    from shared.db import session_scope, create_engine_with_pool
    from shared.config import Settings
    from tests.integration.conftest import client
    
    settings = Settings(app_env="test")
    
    # Create a slot
    with session_scope(settings) as session:
        from models import Slot
        slot = session.query(Slot).filter(Slot.id == "slot-concurrent-001").first()
        if not slot:
            slot = Slot(
                id="slot-concurrent-001",
                clinician_id="clinician-001",
                starts_at=time.time(),
                ends_at=time.time() + 1800,
                status="open",
            )
            session.add(slot)
            session.flush()
    
    results = {"success": 0, "slot_taken": 0}
    errors = []
    
    def book_slot():
        try:
            response = client.post(
                "/api/v1/appointments",
                json={
                    "patient_id": "patient-concurrent-001",
                    "slot_id": "slot-concurrent-001",
                },
                headers={"X-Correlation-ID": f"concurrent-{threading.current_thread().name}"},
            )
            
            if response.status_code == 201 or response.status_code == 200:
                results["success"] += 1
            elif response.status_code == 409:
                results["slot_taken"] += 1
            else:
                errors.append(f"Unexpected status: {response.status_code}")
        except Exception as e:
            errors.append(str(e))
    
    threads = []
    for i in range(20):
        t = threading.Thread(target=book_slot)
        threads.append(t)
    
    # Start all threads
    for t in threads:
        t.start()
    
    # Wait for all threads to complete
    for t in threads:
        t.join(timeout=10)
    
    assert results["success"] == 1, f"Expected 1 success, got {results['success']}"
    assert results["slot_taken"] == 19, f"Expected 19 SLOT_TAKEN, got {results['slot_taken']}"
    assert len(errors) == 0, f"Errors: {errors}"