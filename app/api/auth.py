from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.supabase_client import verify_supabase_token, supabase
from app.core.deps import get_current_user
from app.services.storage_service import delete_prescription_image
from app.models.models import User
from typing import Optional
router = APIRouter(prefix="/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    token: str
    full_name: str
    email: str = None
    phone: Optional[str] = None


class TokenRequest(BaseModel):
    token: str


@router.post("/register")
def register_user(request: RegisterRequest, db: Session = Depends(get_db)):
    # Verify Supabase token
    decoded = verify_supabase_token(request.token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    supabase_uid = decoded["sub"]

    # Check if user already exists
    existing_user = db.query(User).filter(
        User.supabase_uid == supabase_uid
    ).first()

    if existing_user:
        return {
            "status": "success",
            "message": "User already registered",
            "user_id": str(existing_user.id),
            "full_name": existing_user.full_name,
            "is_new_user": False
        }

    # Create new user
    new_user = User(
        supabase_uid=supabase_uid,
        # The email Supabase verified wins. The typed one is only used when the
        # sign-in carries no email at all (phone sign-in), so nobody can claim
        # an address that isn't theirs.
        email=decoded.get("email") or request.email or None,
        phone=request.phone or decoded.get("phone") or None,
        full_name=request.full_name,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "status": "success",
        "message": "User registered successfully",
        "user_id": str(new_user.id),
        "full_name": new_user.full_name,
        "is_new_user": True
    }


@router.post("/verify")
def verify_token(request: TokenRequest, db: Session = Depends(get_db)):
    # Called every time user opens app
    # Checks if user exists in our DB
    decoded = verify_supabase_token(request.token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(
        User.supabase_uid == decoded["sub"]
    ).first()

    return {
        "status": "success",
        "uid": decoded["sub"],
        "email": decoded.get("email", ""),
        "phone": decoded.get("phone", ""),
        "is_registered": user is not None,
        "user_id": str(user.id) if user else None,
        "full_name": user.full_name if user else None
    }


@router.get("/me")
def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "user_id": str(current_user.id),
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "created_at": current_user.created_at,
        "is_active": current_user.is_active
    }


@router.delete("/delete-account")
def delete_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from sqlalchemy import or_
    from app.models.models import (
        Reminder, Medicine, Prescription, Doctor, AccessGrant, ShareCode,
    )
    user_id = current_user.id
    supabase_uid = current_user.supabase_uid
    image_paths = [
        row.file_url
        for row in db.query(Prescription.file_url).filter(Prescription.user_id == user_id)
        if row.file_url
    ]

    # Rows that belong to other people but point at this account: keep them,
    # drop the link. (An appointment this user proposed as a doctor is still
    # the patient's appointment.)
    db.query(Reminder).filter(Reminder.proposed_by == user_id, Reminder.user_id != user_id).update(
        {Reminder.proposed_by: None}, synchronize_session=False
    )
    db.query(ShareCode).filter(ShareCode.redeemed_by == user_id, ShareCode.patient_id != user_id).update(
        {ShareCode.redeemed_by: None}, synchronize_session=False
    )

    # Everything the user owns, children before parents.
    db.query(Reminder).filter(Reminder.user_id == user_id).delete(synchronize_session=False)
    db.query(Medicine).filter(Medicine.user_id == user_id).delete(synchronize_session=False)
    db.query(Prescription).filter(Prescription.user_id == user_id).delete(synchronize_session=False)
    db.query(Doctor).filter(Doctor.user_id == user_id).delete(synchronize_session=False)
    db.query(AccessGrant).filter(
        or_(AccessGrant.patient_id == user_id, AccessGrant.linked_user_id == user_id)
    ).delete(synchronize_session=False)
    db.query(ShareCode).filter(ShareCode.patient_id == user_id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
    db.commit()

    # Stored scans go only after the rows are gone for good.
    for path in image_paths:
        delete_prescription_image(path)

    # Delete the actual Supabase Auth user (requires the secret key)
    supabase.auth.admin.delete_user(supabase_uid)

    return { "status": "success", "message": "Account deleted" }
