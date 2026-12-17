"""Appointments repository for database operations."""

from sqlalchemy import select, and_, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from shared.db import session_scope
from .. import models, schemas


def get_open_slots(clinician_id=None, date_from=None, date_to=None):
    """Get open slots, optionally filtered by clinician and date range."""
    stmt = select(models.Slot).where(models.Slot.status == 'open')
    
    if clinician_id:
        stmt = stmt.where(models.Slot.clinician_id == clinician_id)
    
    if date_from:
        stmt = stmt.where(models.Slot.starts_at >= date_from)
    
    if date_to:
        stmt = stmt.where(models.Slot.ends_at <= date_to)
    
    stmt = stmt.order_by(models.Slot.starts_at)
    
    with session_scope() as session:
        result = session.execute(stmt)
        return result.scalars().all()


def get_slot(slot_id):
    """Get a slot by ID."""
    with session_scope() as session:
        return session.query(models.Slot).filter(models.Slot.id == slot_id).first()


def get_appointment(appointment_id):
    """Get an appointment by ID."""
    with session_scope() as session:
        return session.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()


def get_appointments_by_patient(patient_id):
    """Get appointments by patient ID."""
    with session_scope() as session:
        stmt = select(models.Appointment).where(models.Appointment.patient_id == patient_id)
        result = session.execute(stmt)
        return result.scalars().all()


def get_appointments_by_clinician(clinician_id):
    """Get appointments by clinician ID."""
    with session_scope() as session:
        stmt = select(models.Appointment).where(models.Appointment.clinician_id == clinician_id)
        result = session.execute(stmt)
        return result.scalars().all()


def book_appointment(patient_id, clinician_id, slot_id, created_by):
    """Book an appointment in one transaction.
    
    Steps:
    1. Check slot is open
    2. Update slot status to 'booked'
    3. Insert appointment record
    4. Insert audit event
    5. Commit all in one transaction
    
    Returns:
        (appointment_dict, error_dict)
        - On success: (appointment_dict, None)
        - On failure: (None, error_dict)
    """
    try:
        with session_scope() as session:
            # Check slot is open and book it with FOR UPDATE
            result = session.execute(
                select(models.Slot)
                .where(models.Slot.id == slot_id)
                .where(models.Slot.status == 'open')
                .with_for_update()
            )
            slot = result.scalar_one_or_none()
            
            if slot is None:
                # Slot not found or not open
                if session.query(models.Slot).filter(models.Slot.id == slot_id).first() is None:
                    return None, {"code": "NOT_FOUND", "message": "Slot not found"}
                else:
                    return None, {"code": "SLOT_TAKEN", "message": "Slot not open"}
            
            # Book the slot
            slot.status = 'booked'
            session.add(slot)
            
            # Create appointment
            from datetime import datetime, timezone
            from uuid import uuid4
            
            appointment_id = str(uuid4())
            appointment = models.Appointment(
                id=uuid4(),
                patient_id=patient_id,
                clinician_id=clinician_id,
                slot_id=slot_id,
                status='booked',
                created_by=created_by,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
                version=1,
            )
            session.add(appointment)
            
            # Insert audit event
            audit_event = models.AuditEvent(
                occurred_at=datetime.now(timezone.utc),
                entity_type="appointment",
                entity_id=str(appointment.id),
                from_state=None,
                to_state="booked",
                actor=str(created_by),
                correlation_id=None,
                detail=None,
            )
            session.add(audit_event)
            
            session.flush()
            
            appointment_dict = {
                "id": str(appointment.id),
                "patient_id": str(appointment.patient_id),
                "clinician_id": str(appointment.clinician_id),
                "slot_id": str(appointment.slot_id),
                "status": appointment.status,
                "created_at": appointment.created_at.isoformat(),
            }
            
            return appointment_dict, None
            
    except AppError:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Unexpected error booking appointment: {e}")
        return None, {"code": "DEPENDENCY_UNAVAILABLE", "message": "Database error"}


def cancel_appointment(appointment_id, cancelled_by):
    """Cancel an appointment.
    
    Steps:
    1. Lock the appointment for update
    2. If already cancelled, return unchanged (200)
    3. If booked, set status to 'cancelled' and reopen the slot
    4. Insert audit event
    5. Commit all in one transaction
    """
    try:
        with session_scope() as session:
            # Lock appointment for update
            appointment = session.query(models.Appointment).with_for_update().get(appointment_id)
            
            if appointment is None:
                return None, {"code": "NOT_FOUND", "message": "Appointment not found"}
            
            if appointment.status == 'cancelled':
                # Already cancelled, return unchanged
                return {"id": str(appointment.id), "status": "cancelled"}, None
            
            if appointment.status == 'booked':
                # Set appointment to cancelled
                appointment.status = 'cancelled'
                appointment.updated_at = datetime.now(timezone.utc)
                
                # Reopen the slot
                slot = session.query(models.Slot).filter(models.Slot.id == appointment.slot_id).first()
                if slot:
                    slot.status = 'open'
                    slot.updated_at = datetime.now(timezone.utc)
            
            # Insert audit event
            audit_event = models.AuditEvent(
                occurred_at=datetime.now(timezone.utc),
                entity_type="appointment",
                entity_id=str(appointment.id),
                from_state=appointment.status if appointment.status != 'cancelled' else 'cancelled',
                to_state="cancelled",
                actor=str(cancelled_by),
                correlation_id=None,
                detail=None,
            )
            session.add(audit_event)
            
            session.flush()
            
            return {"id": str(appointment.id), "status": appointment.status}, None
            
    except AppError:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Unexpected error cancelling appointment: {e}")
        return None, {"code": "DEPENDENCY_UNAVAILABLE", "message": "Database error"}


def reschedule_appointment(appointment_id, new_slot_id, rescheduled_by):
    """Reschedule an appointment.
    
    Steps:
    1. Lock the appointment and relevant slots for update (ascending id to avoid deadlocks)
    2. Check the new slot is open
    3. Update both slots and the appointment in one transaction
    4. Insert audit event
    5. Commit all in one transaction
    """
    try:
        with session_scope() as session:
            # Lock appointment and slots for update (ascending id to avoid deadlocks)
            appointment = session.query(models.Appointment).with_for_update().get(appointment_id)
            
            if appointment is None:
                return None, {"code": "NOT_FOUND", "message": "Appointment not found"}
            
            if appointment.status == 'cancelled':
                return None, {"code": "INVALID_STATE", "message": "Cannot reschedule cancelled appointment"}
            
            # Check new slot is open, locking it
            new_slot = session.query(models.Slot).with_for_update().filter(models.Slot.id == new_slot_id).first()
            if new_slot is None or new_slot.status != 'open':
                return None, {"code": "SLOT_TAKEN", "message": "New slot not open"}
            
            # Check old slot exists and is booked, locking it
            old_slot = session.query(models.Slot).with_for_update().filter(models.Slot.id == appointment.slot_id).first()
            if old_slot is None or old_slot.status != 'booked':
                return None, {"code": "INVALID_STATE", "message": "Old slot not booked"}
            
            # Update slots: old slot becomes open, new slot becomes booked
            # Lock in ascending id order to avoid deadlocks
            slots_to_update = [old_slot, new_slot]
            slots_to_update.sort(key=lambda s: s.id)
            
            for s in slots_to_update:
                s.status = 'open' if s.id == old_slot.id else 'booked'
                s.updated_at = datetime.now(timezone.utc)
            
            # Update appointment
            appointment.slot_id = new_slot_id
            appointment.version += 1
            appointment.updated_at = datetime.now(timezone.utc)
            
            # Insert audit event
            audit_event = models.AuditEvent(
                occurred_at=datetime.now(timezone.utc),
                entity_type="appointment",
                entity_id=str(appointment.id),
                from_state=appointment.status,
                to_state="rescheduled",
                actor=str(rescheduled_by),
                correlation_id=None,
                detail=None,
            )
            session.add(audit_event)
            
            session.flush()
            
            return {
                "id": str(appointment.id),
                "status": appointment.status,
                "old_slot_status": old_slot.status,
                "new_slot_status": new_slot.status,
            }, None
            
    except AppError:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Unexpected error rescheduling appointment: {e}")
        return None, {"code": "DEPENDENCY_UNAVAILABLE", "message": "Database error"}