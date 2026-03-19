from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Header
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.firebase import verify_firebase_token
from app.services.ocr_service import extract_text_from_bytes
from app.services.nlp_service import process_prescription
from app.services.summary_service import generate_summary
from app.services.reminder_service import generate_reminder_schedule
from app.models.models import Prescription, User, Medicine 
from app.services.summary_service import generate_summary, generate_full_summary 

router = APIRouter(prefix="/upload", tags=["Upload"])


def get_current_user(authorization: str = Header(...), db: Session = Depends(get_db)):
    token = authorization.replace("Bearer ", "")
    decoded = verify_firebase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.firebase_uid == decoded["uid"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/prescription")
async def upload_prescription(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    allowed_types = ["image/jpeg", "image/png", "image/jpg", "application/pdf"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG, PNG and PDF files allowed")

    image_bytes = await file.read()

    try:
        ocr_text = extract_text_from_bytes(image_bytes)
        nlp_result = process_prescription(ocr_text)
        summary = generate_summary(nlp_result["medicines"], nlp_result["cleaned_text"])
        reminder_schedule = generate_reminder_schedule(nlp_result["medicines"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    prescription = Prescription(
        user_id=current_user.id,
        file_url="",
        file_type=file.content_type,
        ocr_text=ocr_text,
        ai_summary=summary,
        nlp_result=nlp_result,
    )
    db.add(prescription)
    db.flush()

    for med in nlp_result["medicines"]:
        medicine = Medicine(
            prescription_id=prescription.id,
            user_id=current_user.id,
            name=med.get("name", ""),
            dosage=med.get("dosage", ""),
            frequency=med.get("frequency", ""),
            duration=med.get("duration", ""),
        )
        db.add(medicine)

    db.commit()
    db.refresh(prescription)

    return {
        "status": "success",
        "prescription_id": str(prescription.id),
        "summary": summary,
        "medicines": nlp_result["medicines"],
        "reminder_schedule": reminder_schedule,
    }


@router.post("/test-ocr")
async def test_ocr(file: UploadFile = File(...)):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await file.read()

    try:
        ocr_text = extract_text_from_bytes(image_bytes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR failed: {str(e)}")

    return {
        "status": "success",
        "ocr_text": ocr_text
    }


@router.post("/test-nlp")
async def test_nlp(file: UploadFile = File(...)):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await file.read()

    try:
        ocr_text = extract_text_from_bytes(image_bytes)
        nlp_result = process_prescription(ocr_text)
        full_summary = generate_full_summary(
            nlp_result["medicines"],
            nlp_result["cleaned_text"]
        )
        reminder_schedule = generate_reminder_schedule(nlp_result["medicines"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    return {
        "status": "success",
        "ocr_text": ocr_text,
        "nlp_result": nlp_result,
        "structured_summary": full_summary["structured_summary"],
        "ai_description": full_summary["ai_description"],
        "reminder_schedule": reminder_schedule,
    }