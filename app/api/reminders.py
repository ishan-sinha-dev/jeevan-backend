from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import Reminder, User
from datetime import datetime, timedelta
from typing import Optional
from app.utils.clock import utcnow

router = APIRouter(prefix="/reminders", tags=["Reminders"])


class CreateMedicineReminderRequest(BaseModel):
    medicine_id: Optional[str] = None
    title: str
    scheduled_time: str
    dosage: Optional[str] = None
    notes: Optional[str] = None


class CreateAppointmentReminderRequest(BaseModel):
    title: str
    scheduled_time: str
    doctor_name: Optional[str] = None
    location: Optional[str] = None
    notes: Optional[str] = None


class UpdateReminderRequest(BaseModel):
    scheduled_time: Optional[str] = None
    is_active: Optional[bool] = None
    doctor_name: Optional[str] = None
    location: Optional[str] = None
    notes: Optional[str] = None


def create_escalating_reminders(
    db,
    user_id,
    title: str,
    reminder_type: str,
    appointment_time: datetime,
    medicine_id=None,
    dosage=None,
    doctor_name=None,
    location=None,
    notes=None
):
    reminders_to_create = []

    if reminder_type == "medicine":
        # One reminder per dose, at the dose time. Doses are already spaced by
        # the patient's own schedule (e.g. 3x a day), so advance warnings
        # ("tomorrow", "6 hours before") don't apply to medicine.
        offsets = [timedelta(hours=0)]
        labels = [title]

    elif reminder_type == "appointment":
        # Appointment escalation: 1 day before, 2 hours before, 30 mins before
        offsets = [
            timedelta(days=1),
            timedelta(hours=2),
            timedelta(minutes=30),
            timedelta(seconds=0)
        ]
        labels = [
            f"Appointment tomorrow — {title}",
            f"Appointment in 2 hours — {title}",
            f"Appointment in 30 minutes — {title}",
            title,
        ]

    for offset, label in zip(offsets, labels):
        reminder_time = appointment_time - offset if offset.total_seconds() > 0 else appointment_time
        reminder = Reminder(
            user_id=user_id,
            medicine_id=medicine_id,
            title=label,
            reminder_type=reminder_type,
            scheduled_time=reminder_time,
            dosage=dosage,
            doctor_name=doctor_name,
            location=location,
            notes=notes,
            is_active=True,
            is_taken=False
        )
        reminders_to_create.append(reminder)
        db.add(reminder)

    return reminders_to_create


@router.post("/medicine")
def create_medicine_reminder(
    request: CreateMedicineReminderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        scheduled_time = datetime.strptime(request.scheduled_time, "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid time format. Use YYYY-MM-DD HH:MM"
        )

    reminders = create_escalating_reminders(
        db=db,
        user_id=current_user.id,
        title=request.title,
        reminder_type="medicine",
        appointment_time=scheduled_time,
        medicine_id=request.medicine_id,
        dosage=request.dosage,
        notes=request.notes,
    )
    db.commit()

    return {
        "status": "success",
        "message": f"{len(reminders)} medicine reminders created with escalation",
        "title": request.title,
        "scheduled_time": scheduled_time,
        "escalation_reminders": len(reminders)
    }


@router.post("/medicine/bulk")
def create_bulk_medicine_reminders(
    requests: list[CreateMedicineReminderRequest],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    total_created = 0
    for request in requests:
        try:
            scheduled_time = datetime.strptime(request.scheduled_time, "%Y-%m-%d %H:%M")
        except ValueError:
            continue

        reminders = create_escalating_reminders(
            db=db,
            user_id=current_user.id,
            title=request.title,
            reminder_type="medicine",
            appointment_time=scheduled_time,
            medicine_id=request.medicine_id,
            dosage=request.dosage,
            notes=request.notes,
        )
        total_created += len(reminders)

    db.commit()

    return {
        "status": "success",
        "message": f"{total_created} medicine reminders created successfully",
        "total_created": total_created
    }



@router.post("/appointment")
def create_appointment_reminder(
    request: CreateAppointmentReminderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        scheduled_time = datetime.strptime(request.scheduled_time, "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid time format. Use YYYY-MM-DD HH:MM"
        )

    reminders = create_escalating_reminders(
        db=db,
        user_id=current_user.id,
        title=request.title,
        reminder_type="appointment",
        appointment_time=scheduled_time,
        doctor_name=request.doctor_name,
        location=request.location,
        notes=request.notes,
    )
    db.commit()

    return {
        "status": "success",
        "message": f"{len(reminders)} appointment reminders created with escalation",
        "title": request.title,
        "doctor_name": request.doctor_name,
        "location": request.location,
        "scheduled_time": scheduled_time,
        "escalation_reminders": len(reminders)
    }


@router.get("/")
def get_all_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reminders = db.query(Reminder).filter(
        Reminder.user_id == current_user.id,
        Reminder.is_active == True
    ).order_by(Reminder.scheduled_time.asc()).all()

    medicines = []
    appointments = []

    for r in reminders:
        item = {
            "reminder_id": str(r.id),
            "title": r.title,
            "reminder_type": r.reminder_type,
            "scheduled_time": r.scheduled_time,
            "is_taken": r.is_taken,
            "is_active": r.is_active,
            "notes": r.notes,
        }
        if r.reminder_type == "medicine":
            item["medicine_id"] = str(r.medicine_id) if r.medicine_id else None
            item["dosage"] = r.dosage
            item["notes"] = r.notes
            medicines.append(item)
        elif r.reminder_type == "appointment":
            item["doctor_name"] = r.doctor_name
            item["location"] = r.location
            item["notes"] = r.notes
            item["proposed_by"] = str(r.proposed_by) if r.proposed_by else None
            item["confirmed_at"] = r.confirmed_at
            item["appointment_status"] = r.appointment_status
            appointments.append(item)

    return {
        "status": "success",
        "total": len(reminders),
        "medicine_reminders": medicines,
        "appointment_reminders": appointments
    }


@router.put("/{reminder_id}")
def update_reminder(
    reminder_id: str,
    request: UpdateReminderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == current_user.id
    ).first()

    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if request.scheduled_time:
        try:
            reminder.scheduled_time = datetime.strptime(
                request.scheduled_time, "%Y-%m-%d %H:%M"
            )
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid time format. Use YYYY-MM-DD HH:MM"
            )

    if request.is_active is not None:
        reminder.is_active = request.is_active

    if request.doctor_name:
        reminder.doctor_name = request.doctor_name

    if request.location:
        reminder.location = request.location

    if request.notes:
        reminder.notes = request.notes

    db.commit()
    db.refresh(reminder)

    return {
        "status": "success",
        "message": "Reminder updated successfully",
        "reminder_id": str(reminder.id),
        "scheduled_time": reminder.scheduled_time,
    }


@router.patch("/{reminder_id}/taken")
def mark_as_taken(
    reminder_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == current_user.id
    ).first()

    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    reminder.is_taken = True
    db.commit()

    return {
        "status": "success",
        "message": "Marked as taken" if reminder.reminder_type == "medicine" else "Appointment attended",
        "reminder_id": str(reminder.id),
    }


@router.delete("/{reminder_id}")
def delete_reminder(
    reminder_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == current_user.id
    ).first()

    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    # If medicine reminder — delete all escalation reminders with same title
    if reminder.reminder_type == "medicine":
        db.query(Reminder).filter(
            Reminder.user_id == current_user.id,
            Reminder.reminder_type == "medicine",
            Reminder.title.in_([
                reminder.title,
                f"Medicine reminder — tomorrow",
                f"Medicine reminder — 6 hours",
            ]),
            # Only delete escalations created around the same time
            Reminder.scheduled_time.between(
                reminder.scheduled_time - timedelta(days=2),
                reminder.scheduled_time + timedelta(hours=1)
            )
        ).delete(synchronize_session=False)

    # If appointment — delete all escalation reminders
    elif reminder.reminder_type == "appointment":
        db.query(Reminder).filter(
            Reminder.user_id == current_user.id,
            Reminder.reminder_type == "appointment",
            Reminder.title.in_([
                reminder.title,
                f"Appointment tomorrow — {reminder.title}",
                f"Appointment in 2 hours — {reminder.title}",
                f"Appointment in 30 minutes — {reminder.title}",
            ])
        ).delete(synchronize_session=False)
    else:
        db.delete(reminder)

    db.commit()

    return {
        "status": "success",
        "message": "Reminder and escalations deleted successfully"
    }


@router.patch("/{reminder_id}/confirm")
def confirm_appointment(
    reminder_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Patient accepting a doctor-proposed appointment. Confirms this row and
    its escalation siblings (same title-based grouping delete_reminder uses).
    The caller is responsible for scheduling the local alarms right after —
    this endpoint returns everything needed for that call."""
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == current_user.id,
        Reminder.reminder_type == "appointment"
    ).first()

    if not reminder:
        raise HTTPException(status_code=404, detail="Appointment not found")

    siblings = db.query(Reminder).filter(
        Reminder.user_id == current_user.id,
        Reminder.reminder_type == "appointment",
        Reminder.title.in_([
            reminder.title,
            f"Appointment tomorrow — {reminder.title}",
            f"Appointment in 2 hours — {reminder.title}",
            f"Appointment in 30 minutes — {reminder.title}",
        ])
    ).all()

    now = utcnow()
    for r in siblings:
        r.confirmed_at = now
    db.commit()

    return {
        "status": "success",
        "message": "Appointment confirmed",
        "reminder_id": str(reminder.id),
        "title": reminder.title,
        "scheduled_time": reminder.scheduled_time,
        "doctor_name": reminder.doctor_name,
        "location": reminder.location,
        "notes": reminder.notes,
    }


class AppointmentAttendanceRequest(BaseModel):
    status: str  # attended or missed
    prescription_id: Optional[str] = None  # if they upload report after attending


@router.get("/pending-appointments")
def get_pending_appointments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Get all past appointments not yet marked as attended or missed
    now = utcnow()

    pending = db.query(Reminder).filter(
        Reminder.user_id == current_user.id,
        Reminder.reminder_type == "appointment",
        Reminder.scheduled_time < now,
        Reminder.appointment_status == None,
        Reminder.is_active == True
    ).all()

    result = []
    for r in pending:
        result.append({
            "reminder_id": str(r.id),
            "title": r.title,
            "doctor_name": r.doctor_name,
            "location": r.location,
            "scheduled_time": r.scheduled_time,
            "notes": r.notes,
        })

    return {
        "status": "success",
        "pending_count": len(result),
        "pending_appointments": result
    }


@router.patch("/{reminder_id}/attendance")
def mark_appointment_attendance(
    reminder_id: str,
    request: AppointmentAttendanceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.user_id == current_user.id,
        Reminder.reminder_type == "appointment"
    ).first()

    if not reminder:
        raise HTTPException(status_code=404, detail="Appointment not found")

    if request.status not in ["attended", "missed"]:
        raise HTTPException(
            status_code=400,
            detail="Status must be attended or missed"
        )

    reminder.appointment_status = request.status
    reminder.attended_at = utcnow()

    # Link prescription if user uploaded after attending
    if request.prescription_id and request.status == "attended":
        reminder.linked_prescription_id = request.prescription_id

    db.commit()
    db.refresh(reminder)

    if request.status == "attended":
        return {
            "status": "success",
            "message": "Great! Appointment marked as attended",
            "reminder_id": str(reminder.id),
            "appointment_status": reminder.appointment_status,
            "show_upload_prompt": True,
            "linked_prescription_id": str(reminder.linked_prescription_id) if reminder.linked_prescription_id else None
        }
    else:
        return {
            "status": "success",
            "message": "Appointment marked as missed",
            "reminder_id": str(reminder.id),
            "appointment_status": reminder.appointment_status,
            "show_reschedule_prompt": True,
        }
