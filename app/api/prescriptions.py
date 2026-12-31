import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import Prescription, Medicine, Reminder, User
from app.services.storage_service import get_prescription_url, delete_prescription_image
from app.utils.helpers import visit_label, attach_visit_info

router = APIRouter(prefix="/prescriptions", tags=["Prescriptions"])


@router.get("/")
def get_all_prescriptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    prescriptions = db.query(Prescription).filter(
        Prescription.user_id == current_user.id
    ).all()

    result = []
    for p, visit_number, visit_date in attach_visit_info(prescriptions):
        result.append({
            "prescription_id": str(p.id),
            "name": p.name,
            "file_type": p.file_type,
            "ai_summary": p.ai_summary,
            "ai_description": p.ai_description,
            "created_at": p.created_at,
            "prescription_date": visit_date,
            "doctor_id": str(p.doctor_id) if p.doctor_id else None,
            "doctor_name": p.doctor.name if p.doctor else None,
            "hospital": p.hospital,
            "visit_number": visit_number,
            "visit_label": visit_label(visit_number),
            "medicine_count": len(p.medicines)
        })

    return {
        "status": "success",
        "total": len(result),
        "prescriptions": result
    }


@router.get("/{prescription_id}")
def get_prescription_detail(
    prescription_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id,
        Prescription.user_id == current_user.id
    ).first()

    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    # Visit number/date: computed against all of this patient's prescriptions,
    # same rule the list endpoint uses, so the two screens always agree.
    sibling_prescriptions = db.query(Prescription).filter(
        Prescription.user_id == current_user.id
    ).all()
    visit_number, visit_date = next(
        (n, d) for p, n, d in attach_visit_info(sibling_prescriptions) if p.id == prescription.id
    )

    # Generate fresh signed URL for viewing image
    view_url = get_prescription_url(prescription.file_url)

    # Get medicines for this prescription
    medicines = db.query(Medicine).filter(
        Medicine.prescription_id == prescription.id
    ).all()

    medicines_list = []
    for med in medicines:
        medicines_list.append({
            "medicine_id": str(med.id),
            "name": med.name,
            "form": med.form,
            "dosage": med.dosage,
            "frequency": med.frequency,
            "duration": med.duration,
        })

    return {
        "status": "success",
        "prescription_id": str(prescription.id),
        "name": prescription.name,
        "view_url": view_url,
        "ocr_text": prescription.ocr_text,
        "ai_summary": prescription.ai_summary,
        "ai_description": prescription.ai_description,
        "medicines": medicines_list,
        "created_at": prescription.created_at,
        "prescription_date": visit_date,
        "doctor_id": str(prescription.doctor_id) if prescription.doctor_id else None,
        "doctor_name": prescription.doctor.name if prescription.doctor else None,
        "hospital": prescription.hospital,
        "visit_number": visit_number,
        "visit_label": visit_label(visit_number),
    }


@router.delete("/{prescription_id}")
def delete_prescription(
    prescription_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        prescription_uuid = uuid.UUID(prescription_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Prescription not found")

    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_uuid,
        Prescription.user_id == current_user.id
    ).first()

    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    # Reminders outlive the report they came from: the patient may still be
    # taking the medicine or attending the appointment. Keep them, but drop
    # their links to the rows that are about to go.
    medicine_ids = [
        row.id for row in db.query(Medicine.id).filter(Medicine.prescription_id == prescription.id)
    ]
    if medicine_ids:
        db.query(Reminder).filter(Reminder.medicine_id.in_(medicine_ids)).update(
            {Reminder.medicine_id: None}, synchronize_session=False
        )
    db.query(Reminder).filter(Reminder.linked_prescription_id == prescription.id).update(
        {Reminder.linked_prescription_id: None}, synchronize_session=False
    )

    db.query(Medicine).filter(
        Medicine.prescription_id == prescription.id
    ).delete(synchronize_session=False)

    file_path = prescription.file_url
    db.delete(prescription)
    db.commit()

    # Remove the stored scan only once the row is gone for good, so a failed
    # delete never leaves a prescription pointing at a missing image.
    if file_path:
        delete_prescription_image(file_path)

    return {
        "status": "success",
        "message": "Prescription deleted successfully"
    }
