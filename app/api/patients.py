from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.deps import get_current_user, require_patient_access
from app.models.models import User, Prescription, Reminder
from app.api.reminders import create_escalating_reminders
from app.utils.helpers import visit_label, attach_visit_info

router = APIRouter(prefix="/patients", tags=["Patients"])

# Escalation-sibling title prefixes created by create_escalating_reminders for
# reminder_type="appointment" — same list delete_reminder/confirm_appointment
# use to group a headline reminder with its reminders. Excluded here so the
# doctor/caregiver views show one card per appointment, not four.
_APPOINTMENT_ESCALATION_PREFIXES = [
    "Appointment tomorrow — ",
    "Appointment in 2 hours — ",
    "Appointment in 30 minutes — ",
]


class ProposeAppointmentRequest(BaseModel):
    title: str
    scheduled_time: str  # "YYYY-MM-DD HH:MM"
    location: Optional[str] = None
    notes: Optional[str] = None


@router.get("/{patient_id}/prescriptions")
def get_patient_prescriptions(
    patient_id: str,
    db: Session = Depends(get_db),
    _grant=Depends(require_patient_access()),
):
    """Caregiver or doctor view of a linked patient's prescriptions, with the
    same visit numbering the patient's own app shows."""
    prescriptions = db.query(Prescription).filter(
        Prescription.user_id == patient_id
    ).all()

    return {
        "status": "success",
        "prescriptions": [
            {
                "prescription_id": str(p.id),
                "name": p.name,
                "ai_summary": p.ai_summary,
                "ai_description": p.ai_description,
                "created_at": p.created_at,
                "prescription_date": visit_date,
                "doctor_id": str(p.doctor_id) if p.doctor_id else None,
                "doctor_name": p.doctor.name if p.doctor else None,
                "hospital": p.hospital,
                "visit_number": visit_number,
                "visit_label": visit_label(visit_number),
            }
            for p, visit_number, visit_date in attach_visit_info(prescriptions)
        ],
    }


@router.get("/{patient_id}/appointments")
def get_patient_appointments(
    patient_id: str,
    db: Session = Depends(get_db),
    _grant=Depends(require_patient_access()),
):
    """Caregiver or doctor view of a linked patient's appointments — one
    headline card per appointment (escalation siblings excluded)."""
    query = db.query(Reminder).filter(
        Reminder.user_id == patient_id,
        Reminder.reminder_type == "appointment",
        Reminder.is_active == True,
    )
    for prefix in _APPOINTMENT_ESCALATION_PREFIXES:
        query = query.filter(~Reminder.title.startswith(prefix))

    appointments = query.order_by(Reminder.scheduled_time.asc()).all()

    return {
        "status": "success",
        "appointments": [
            {
                "reminder_id": str(r.id),
                "title": r.title,
                "scheduled_time": r.scheduled_time,
                "doctor_name": r.doctor_name,
                "location": r.location,
                "notes": r.notes,
                "proposed_by": str(r.proposed_by) if r.proposed_by else None,
                "confirmed_at": r.confirmed_at,
                "appointment_status": r.appointment_status,
            }
            for r in appointments
        ],
    }


@router.get("/{patient_id}/reminders")
def get_patient_reminders(
    patient_id: str,
    db: Session = Depends(get_db),
    _grant=Depends(require_patient_access(roles={"caregiver"})),
):
    """Caregiver-only: every active reminder row (medicine + appointment,
    including escalation siblings) for a linked patient — the caregiver's
    device mirrors one local alarm per row, same as the patient's own app."""
    reminders = db.query(Reminder).filter(
        Reminder.user_id == patient_id,
        Reminder.is_active == True,
    ).order_by(Reminder.scheduled_time.asc()).all()

    return {
        "status": "success",
        "reminders": [
            {
                "reminder_id": str(r.id),
                "title": r.title,
                "reminder_type": r.reminder_type,
                "scheduled_time": r.scheduled_time,
                "is_taken": r.is_taken,
                "dosage": r.dosage,
                "doctor_name": r.doctor_name,
                "location": r.location,
                "notes": r.notes,
            }
            for r in reminders
        ],
    }


@router.post("/{patient_id}/appointments")
def propose_appointment(
    patient_id: str,
    request: ProposeAppointmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _grant=Depends(require_patient_access(roles={"doctor"})),
):
    """Doctor-only write action: proposes an appointment on the patient's
    behalf. Reuses the same escalation helper patient-created appointments
    use; proposed_by marks it pending until the patient confirms."""
    try:
        scheduled_time = datetime.strptime(request.scheduled_time, "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid time format. Use YYYY-MM-DD HH:MM")

    reminders = create_escalating_reminders(
        db=db,
        user_id=patient_id,
        title=request.title,
        reminder_type="appointment",
        appointment_time=scheduled_time,
        doctor_name=current_user.full_name,
        location=request.location,
        notes=request.notes,
    )
    for r in reminders:
        r.proposed_by = current_user.id
    db.commit()

    return {
        "status": "success",
        "message": "Appointment proposed, awaiting patient confirmation",
        "title": request.title,
        "scheduled_time": scheduled_time,
    }
