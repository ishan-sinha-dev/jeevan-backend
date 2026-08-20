from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.supabase_client import verify_supabase_token, supabase
from app.core.deps import get_current_user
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
        email=request.email or decoded.get("email", ""),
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
    # Delete all reminders
    from app.models.models import Reminder, Medicine, Prescription
    db.query(Reminder).filter(Reminder.user_id == current_user.id).delete()

    # Delete all medicines
    db.query(Medicine).filter(Medicine.user_id == current_user.id).delete()

    # Delete all prescriptions
    db.query(Prescription).filter(Prescription.user_id == current_user.id).delete()

    # Delete user row
    supabase_uid = current_user.supabase_uid
    db.delete(current_user)
    db.commit()

    # Delete the actual Supabase Auth user (requires the secret key)
    supabase.auth.admin.delete_user(supabase_uid)

    return { "status": "success", "message": "Account deleted" }
