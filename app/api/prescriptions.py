from fastapi import APIRouter, HTTPException, Depends, Header
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.firebase import verify_firebase_token
from app.models.models import Prescription, Medicine, User
from app.services.storage_service import get_prescription_url

router = APIRouter(prefix="/prescriptions", tags=["Prescriptions"])


def get_current_user(authorization: str = Header(...), db: Session = Depends(get_db)):
    token = authorization.replace("Bearer ", "")
    decoded = verify_firebase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.firebase_uid == decoded["uid"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("/")
def get_all_prescriptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    prescriptions = db.query(Prescription).filter(
        Prescription.user_id == current_user.id
    ).order_by(Prescription.created_at.desc()).all()

    result = []
    for p in prescriptions:
        result.append({
            "prescription_id": str(p.id),
            "name": p.name,
            "file_type": p.file_type,
            "ai_summary": p.ai_summary,
            "ai_description": p.ai_description,
            "created_at": p.created_at,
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
    }


@router.delete("/{prescription_id}")
def delete_prescription(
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

    # Delete medicines first
    db.query(Medicine).filter(
        Medicine.prescription_id == prescription.id
    ).delete()

    # Delete prescription
    db.delete(prescription)
    db.commit()

    return {
        "status": "success",
        "message": "Prescription deleted successfully"
    }