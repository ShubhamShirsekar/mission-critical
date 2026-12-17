"""Appointments domain logic."""

import logging
from sqlalchemy import select, and_, func
from sqlalchemy.dialects.postgresql import insert

from shared.db import session_scope
from shared.errors import AppError, AppError
from . import schemas, models

logger = logging.getLogger(__name__)


def book_appointment(patient_id, clinician_id, slot_id, created_by):
    """Book an appointment.
    
    Steps:
    1. Check slot is open
    2. Update slot status to 'booked'
    3. Insert appointment record
    4. Insert audit event
    5. Commit all in one transaction
    
    Returns:
        appointment dict on success
        AppError.SLOT_TAKEN if slot not open or already booked
        AppError.DEPENDENCY_UNAVAILABLE if DB error
    """
    try:
        with session_scope() as session:
            # Check slot is open and book it
            result = session.execute(
                select(models.Slot)
                .where(models.Slot.clinician_id == clinician_id)
                .where(models.Slot.status == 'open')
                .with_for_update()
            )
            slot = result.scalar_one_or_none()
            
            if slot is None:
                # Slot not found or not open
                if session.query(models.Slot).filter(models.Slot.id == slot_id).first() is None:
                    raise AppError("NOT_FOUND", 404, "Slot not found")
                else:
                    raise AppError("SLOT_TAKEN", 409, "Slot not open")
            
            # Book the slot
            slot.status = 'booked'
            
            # Create appointment
            from datetime import datetime, timezone
            appointment = models.Appointment(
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
            
            return {
                "id": str(appointment.id),
                "patient_id": str(appointment.patient_id),
                "clinician_id": str(appointment.clinician_id),
                "slot_id": str(appointment.slot_id),
                "status": appointment.status,
                "created_at": appointment.created_at.isoformat(),
            }
            
    except AppError:
        raise
    except Exception as e:
        logger.error(f"Unexpected error booking appointment: {e}")
        raise AppError("DEPENDENCY_UNAVAILABLE", 503, "Database error")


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
                raise AppError("NOT_FOUND", 404, "Appointment not found")
            
            if appointment.status == 'cancelled':
                # Already cancelled, return unchanged
                return {"id": str(appointment.id), "status": "cancelled"}
            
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
                from_state=appointment.status,
                to_state="cancelled",
                actor=str(cancelled_by),
                correlation_id=None,
                detail=None,
            )
            session.add(audit_event)
            
            session.flush()
            
            return {"id": str(appointment.id), "status": appointment.status}
            
    except AppError:
        raise
    except Exception as e:
        logger.error(f"Unexpected error cancelling appointment: {e}")
        raise AppError("DEPENDENCY_UNAVAILABLE", 503, "Database error")


def reschedule_appointment(appointment_id, new_slot_id, rescheduled_by):
    """Reschedule an appointment.
    
    Steps:
    1. Lock the appointment and relevant slots for update
    2. Check the new slot is open
    3. Update both slots and the appointment in one transaction
    4. Insert audit event
    5. Commit all in one transaction
    """
    try:
        with session_scope() as session:
            # Lock appointment and slots for update
            appointment = session.query(models.Appointment).with_for_update().get(appointment_id)
            
            if appointment is None:
                raise AppError("NOT_FOUND", 404, "Appointment not found")
            
            if appointment.status == 'cancelled':
                raise AppError("INVALID_STATE", 409, "Cannot reschedule cancelled appointment")
            
            # Check new slot is open
            new_slot = session.query(models.Slot).with_for_update().filter(models.Slot.id == new_slot_id).first()
            if new_slot is None or new_slot.status != 'open':
                raise AppError("SLOT_TAKEN", 409, "New slot not open")
            
            # Check old slot exists and is booked
            old_slot = session.query(models.Slot).with_for_update().filter(models.Slot.id == appointment.slot_id).first()
            if old_slot is None or old_slot.status != 'booked':
                raise AppError("INVALID_STATE", 409, "Old slot not booked")
            
            # Update slots: old slot becomes open, new slot becomes booked
            old_slot.status = 'open'
            old_slot.updated_at = datetime.now(timezone.utc)
            new_slot.status = 'booked'
            new_slot.updated_at = datetime.now(timezone.utc)
            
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
            }
            
    except AppError:
        raise
    except Exception as e:
        logger.error(f"Unexpected error rescheduling appointment: {e}")
        raise AppError("DEPENDENCY_UNAVAILABLE", 503, "Database error")