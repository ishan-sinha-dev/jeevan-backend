from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.firebase import verify_firebase_token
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
    # Verify Firebase token
    decoded = verify_firebase_token(request.token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    firebase_uid = decoded["uid"]

    # Check if user already exists
    existing_user = db.query(User).filter(
        User.firebase_uid == firebase_uid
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
        firebase_uid=firebase_uid,
        email=request.email or decoded.get("email", ""),
        phone=request.phone or decoded.get("phone_number") or None,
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
    decoded = verify_firebase_token(request.token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(
        User.firebase_uid == decoded["uid"]
    ).first()

    return {
        "status": "success",
        "uid": decoded["uid"],
        "email": decoded.get("email", ""),
        "phone": decoded.get("phone_number", ""),
        "is_registered": user is not None,
        "user_id": str(user.id) if user else None,
        "full_name": user.full_name if user else None
    }


@router.get("/me")
def get_profile(
    authorization: str = Header(...),
    db: Session = Depends(get_db)
):
    token = authorization.replace("Bearer ", "")
    decoded = verify_firebase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(
        User.firebase_uid == decoded["uid"]
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "user_id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "created_at": user.created_at,
        "is_active": user.is_active
    }


@router.delete("/delete-account")
def delete_account(
    authorization: str = Header(...),
    db: Session = Depends(get_db)
):
    token = authorization.replace("Bearer ", "")
    decoded = verify_firebase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(
        User.firebase_uid == decoded["uid"]
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Delete all reminders
    from app.models.models import Reminder, Medicine, Prescription
    db.query(Reminder).filter(Reminder.user_id == user.id).delete()

    # Delete all medicines
    db.query(Medicine).filter(Medicine.user_id == user.id).delete()

    # Delete all prescriptions
    db.query(Prescription).filter(Prescription.user_id == user.id).delete()

    # Delete user
    db.delete(user)
    db.commit()

    return { "status": "success", "message": "Account deleted" }