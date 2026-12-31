import uuid
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.services.ocr_service import extract_text_from_bytes
from app.services.nlp_service import process_prescription
from app.services.summary_service import generate_summary
from app.services.reminder_service import generate_reminder_schedule
from app.models.models import Prescription, User, Medicine, Reminder
from app.services.doctor_service import get_or_create_doctor
from app.utils.helpers import visit_label, attach_visit_info
from app.services.summary_service import generate_summary, generate_full_summary
from app.services.storage_service import (
    upload_prescription_image, get_prescription_url, delete_prescription_image,
)
from starlette.concurrency import run_in_threadpool
router = APIRouter(prefix="/upload", tags=["Upload"])

# A phone photo at the app's quality setting is 1-4 MB; this leaves headroom
# while keeping one request from filling the server's memory.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


async def _read_upload(file: UploadFile) -> bytes:
    """Reads the file, refusing empty ones and anything over the size limit
    without ever holding more than the limit in memory."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="That file is too large. Please upload a photo under 10 MB.")
    if not data:
        raise HTTPException(status_code=400, detail="That file is empty. Please try again.")
    return data


def _read_prescription(image_bytes: bytes):
    """OCR -> medicines -> summary -> reminder schedule. Slow and blocking, so
    callers run it on a worker thread."""
    ocr_text = extract_text_from_bytes(image_bytes)
    nlp_result = process_prescription(ocr_text)
    full_summary = generate_full_summary(
        nlp_result["medicines"],
        nlp_result["cleaned_text"],
        nlp_result["prescription_date"],
    )
    reminder_schedule = generate_reminder_schedule(nlp_result["medicines"])
    return ocr_text, nlp_result, full_summary, reminder_schedule


@router.post("/prescription")
async def upload_prescription(
    file: UploadFile = File(...),
    name: str = Form(None),
    # Optional doctor visit details. A doctor name ties the report to that
    # doctor (saved, suggested next time, numbered as a visit); the hospital is
    # kept per visit because one doctor can sit at more than one place.
    doctor_name: str = Form(None),
    hospital: str = Form(None),
    # The attended appointment this report came from, if any.
    appointment_id: str = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    print(f"NAME RECEIVED: {name}")
    # Photos only: the text reader works on images and cannot open a PDF.
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Please upload a photo (JPG or PNG). PDFs are not supported yet.")

    image_bytes = await _read_upload(file)

    # Read and understand the photo first. Nothing is stored until this has
    # worked, so a failed read leaves nothing behind. It runs on a worker
    # thread because OCR and the AI summary take seconds, and running them
    # here would make every other request wait.
    try:
        ocr_text, nlp_result, full_summary, reminder_schedule = await run_in_threadpool(
            _read_prescription, image_bytes
        )
        file_url = await run_in_threadpool(
            upload_prescription_image, image_bytes, file.content_type, str(current_user.id)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    # From here the photo is in storage, so any failure to save must remove it.
    try:
        doctor = get_or_create_doctor(db, current_user.id, doctor_name) if doctor_name else None

        # Save to PostgreSQL
        prescription = Prescription(
            user_id=current_user.id,
            name=name or None,
            doctor_id=doctor.id if doctor else None,
            hospital=(hospital or "").strip() or None,
            file_url=file_url,
            file_type=file.content_type,
            ocr_text=ocr_text,
            ai_summary=full_summary["structured_summary"],
            ai_description=full_summary["ai_description"],
            # The JSON column can't hold a datetime, so keep the date as ISO text here;
            # the real value is stored in prescription_date below.
            nlp_result={
                **nlp_result,
                "prescription_date": nlp_result["prescription_date"].isoformat() if nlp_result["prescription_date"] else None,
            },
            # Fall back to "now" when the document's own date couldn't be read —
            # every prescription needs a visit date to sort/group history by.
            prescription_date=nlp_result["prescription_date"] or datetime.utcnow(),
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

        # Tie the report to the appointment it came from, so the visit is traceable.
        if appointment_id:
            try:
                reminder = db.query(Reminder).filter(
                    Reminder.id == uuid.UUID(appointment_id),
                    Reminder.user_id == current_user.id,
                    Reminder.reminder_type == "appointment",
                ).first()
            except ValueError:
                reminder = None
            if reminder:
                reminder.linked_prescription_id = prescription.id

        db.commit()
    except Exception as e:
        db.rollback()
        await run_in_threadpool(delete_prescription_image, file_url)
        raise HTTPException(status_code=500, detail=f"Could not save the prescription: {str(e)}")
    db.refresh(prescription)

    visit_number = None
    if doctor:
        siblings = db.query(Prescription).filter(Prescription.user_id == current_user.id).all()
        visit_number = next(n for p, n, _ in attach_visit_info(siblings) if p.id == prescription.id)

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
    "doctor": {"doctor_id": str(doctor.id), "name": doctor.name} if doctor else None,
    "hospital": prescription.hospital,
    "visit_number": visit_number,
    "visit_label": visit_label(visit_number),
    }


@router.post("/test-ocr")
async def test_ocr(
    file: UploadFile = File(...),
    # Signed-in users only: these call paid OCR/AI services and write to storage.
    current_user: User = Depends(get_current_user),
):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await _read_upload(file)

    try:
        ocr_text = await run_in_threadpool(extract_text_from_bytes, image_bytes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR failed: {str(e)}")

    return {
        "status": "success",
        "ocr_text": ocr_text
    }


@router.post("/test-nlp")
async def test_nlp(
    file: UploadFile = File(...),
    # Signed-in users only: these call paid OCR/AI services and write to storage.
    current_user: User = Depends(get_current_user),
):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await _read_upload(file)

    try:
        ocr_text, nlp_result, full_summary, reminder_schedule = await run_in_threadpool(
            _read_prescription, image_bytes
        )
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
async def test_storage(
    file: UploadFile = File(...),
    # Signed-in users only: these call paid OCR/AI services and write to storage.
    current_user: User = Depends(get_current_user),
):
    allowed_types = ["image/jpeg", "image/png", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Only JPG and PNG files allowed")

    image_bytes = await _read_upload(file)

    try:
        filename = await run_in_threadpool(
            upload_prescription_image, image_bytes, file.content_type, "test-user"
        )
        view_url = get_prescription_url(filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Storage failed: {str(e)}")

    return {
        "status": "success",
        "filename": filename,
        "view_url": view_url
    }
