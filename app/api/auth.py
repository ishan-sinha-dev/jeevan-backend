from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, EmailStr
from app.core.firebase import verify_firebase_token

router = APIRouter(prefix="/auth", tags=["Auth"])

class TokenRequest(BaseModel):
    token: str

@router.post("/verify")
def verify_token(request: TokenRequest):
    decoded = verify_firebase_token(request.token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return {
        "status": "success",
        "uid": decoded["uid"],
        "email": decoded.get("email", ""),
        "phone": decoded.get("phone_number", ""),
    }

@router.post("/logout")
def logout():
    return {"status": "success", "message": "Logged out successfully"}