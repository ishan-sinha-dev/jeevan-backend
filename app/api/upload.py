from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, Header
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.firebase import verify_firebase_token
from app.services.ocr_service import extract_text_from_bytes
from app.services.nlp_service import process_prescription
from app.services.summary_service import generate_summary
from app.services.reminder_service import generate_reminder_schedule
from app.models.models import Prescription, User, Medicine 
from app.services.summary_service import generate_summary, generate_full_summary 
from app.services.storage_service import upload_prescription_image, get_prescription_url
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
    name: str = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    print(f"NAME RECEIVED: {name}") 
    allowed_types = ["image/jpeg", "image/png", "image/jpg", "application/pdf"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG, PNG and PDF files allowed")

    image_bytes = await file.read()

    try:
        # Upload to Firebase Storage
        file_url = upload_prescription_image(
            image_bytes,
            file.content_type,
            str(current_user.id)
        )

        # OCR
        ocr_text = extract_text_from_bytes(image_bytes)

        # NLP
        nlp_result = process_prescription(ocr_text)

        # Summary + AI description
        full_summary = generate_full_summary(
            nlp_result["medicines"],
            nlp_result["cleaned_text"]
        )

        # Reminder schedule
        reminder_schedule = generate_reminder_schedule(nlp_result["medicines"])

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    # Save to PostgreSQL
    prescription = Prescription(
        user_id=current_user.id,
        name=name or None,
        file_url=file_url,
        file_type=file.content_type,
        ocr_text=ocr_text,
        ai_summary=full_summary["structured_summary"],
        ai_description=full_summary["ai_description"],
        nlp_result=nlp_result,
    )
    db.add(prescription)
    db.flush()

    for med in nlp_result["medicines"]:
        medicine = Medicine(
            prescription_id=prescription.id,
            user_id=current_user.id,
            name=med.get("name", ""),
            form=med.get("form", ""),
            dosage=med.get("dosage", ""),
            frequency=med.get("frequency", ""),
            duration=med.get("duration", ""),
        )
        db.add(medicine)

    db.commit()
    db.refresh(prescription)

# Generate signed URL for immediate viewing
    signed_url = get_prescription_url(file_url)

    return {
    "status": "success",
    "prescription_id": str(prescription.id),
    "file_url": file_url,        # stored path in DB
    "view_url": signed_url,      # temporary URL to view image — expires in 60 mins
    "structured_summary": full_summary["structured_summary"],
    "ai_description": full_summary["ai_description"],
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
@router.post("/test-storage")
async def test_storage(file: UploadFile = File(...)):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await file.read()

    try:
        from app.services.storage_service import upload_prescription_image, get_prescription_url
        filename = upload_prescription_image(image_bytes, file.content_type, "test-user")
        view_url = get_prescription_url(filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Storage failed: {str(e)}")

    return {
        "status": "success",
        "filename": filename,
        "view_url": view_url
    }