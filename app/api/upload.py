from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.firebase import verify_firebase_token
from app.services.ocr_service import extract_text_from_bytes
from app.models.models import Prescription, User
from fastapi import Header
import uuid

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
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR failed: {str(e)}")

    prescription = Prescription(
        user_id=current_user.id,
        file_url="",
        file_type=file.content_type,
        ocr_text=ocr_text,
    )
    db.add(prescription)
    db.commit()
    db.refresh(prescription)

    return {
        "status": "success",
        "prescription_id": str(prescription.id),
        "ocr_text": ocr_text,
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
from app.services.nlp_service import process_prescription

@router.post("/test-nlp")
async def test_nlp(file: UploadFile = File(...)):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await file.read()

    try:
        ocr_text = extract_text_from_bytes(image_bytes)
        nlp_result = process_prescription(ocr_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    return {
        "status": "success",
        "ocr_text": ocr_text,
        "nlp_result": nlp_result
    }    