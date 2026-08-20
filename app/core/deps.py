from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.supabase_client import verify_supabase_token
from app.models.models import User


def get_current_user(authorization: str = Header(...), db: Session = Depends(get_db)) -> User:
    token = authorization.replace("Bearer ", "")
    decoded = verify_supabase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.supabase_uid == decoded["sub"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
