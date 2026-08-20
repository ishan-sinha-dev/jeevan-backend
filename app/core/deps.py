from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.supabase_client import verify_supabase_token
from app.models.models import User, AccessGrant


def get_current_user(authorization: str = Header(...), db: Session = Depends(get_db)) -> User:
    token = authorization.replace("Bearer ", "")
    decoded = verify_supabase_token(token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.supabase_uid == decoded["sub"]).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def require_patient_access(*, roles: set = None):
    """Dependency factory for routes shaped /patients/{patient_id}/...
    Verifies current_user is either the patient themself, or holds an
    AccessGrant to that patient — optionally restricted to specific roles
    (e.g. roles={"doctor"} for the propose-appointment endpoint).
    Returns the AccessGrant used, or None when current_user is the patient.
    """
    def _dep(
        patient_id: str,
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ):
        if str(current_user.id) == patient_id:
            return None

        query = db.query(AccessGrant).filter(
            AccessGrant.patient_id == patient_id,
            AccessGrant.linked_user_id == current_user.id,
        )
        if roles:
            query = query.filter(AccessGrant.role.in_(roles))

        grant = query.first()
        if not grant:
            raise HTTPException(status_code=403, detail="You don't have access to this patient's records")
        return grant

    return _dep
