import random
import string
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import User, AccessGrant, ShareCode

router = APIRouter(prefix="/access", tags=["Access"])

VALID_ROLES = {"caregiver", "doctor"}
# Excludes visually ambiguous characters (0/O, 1/I/L) since a patient will
# often read this aloud or type it from a text message.
CODE_CHARS = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1IL")
CODE_LENGTH = 6
CODE_TTL_HOURS = 24
# How long an unused code survives once the patient leaves Manage Access
# without sharing it — see start_expiry_countdown().
CODE_ABANDON_MINUTES = 10


class GenerateCodeRequest(BaseModel):
    role: str  # "caregiver" or "doctor"


class RedeemCodeRequest(BaseModel):
    code: str
    role: str  # "caregiver" or "doctor" — what the redeemer clicked; must match the code's role


class MirrorAlertsRequest(BaseModel):
    mirror_alerts: bool


def _serialize_user(user: User) -> dict:
    return {
        "id": str(user.id),
        "full_name": user.full_name,
        "email": user.email,
    }


def _generate_unique_code(db: Session) -> str:
    for _ in range(10):
        code = "".join(random.choices(CODE_CHARS, k=CODE_LENGTH))
        if not db.query(ShareCode).filter(ShareCode.code == code).first():
            return code
    raise HTTPException(status_code=500, detail="Could not generate a unique code, try again")


@router.post("/generate-code")
def generate_code(
    request: GenerateCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be 'caregiver' or 'doctor'")

    existing = db.query(ShareCode).filter(
        ShareCode.patient_id == current_user.id,
        ShareCode.role == request.role,
        ShareCode.redeemed_at.is_(None),
        ShareCode.expires_at > datetime.utcnow(),
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"You already have an active {request.role} code — delete it before generating a new one",
        )

    code = ShareCode(
        code=_generate_unique_code(db),
        patient_id=current_user.id,
        role=request.role,
        expires_at=datetime.utcnow() + timedelta(hours=CODE_TTL_HOURS),
    )
    db.add(code)
    db.commit()
    db.refresh(code)

    return {
        "status": "success",
        "code": code.code,
        "role": code.role,
        "expires_at": code.expires_at,
    }


@router.delete("/codes/{code}")
def delete_code(
    code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient side: cancel an unused code — the only way to free up that
    role for a fresh code while the old one is still unredeemed/unexpired."""
    share_code = db.query(ShareCode).filter(
        ShareCode.code == code.strip().upper(),
        ShareCode.patient_id == current_user.id,
    ).first()

    if not share_code:
        raise HTTPException(status_code=404, detail="Code not found")
    if share_code.redeemed_at is not None:
        raise HTTPException(status_code=400, detail="This code has already been used")

    db.delete(share_code)
    db.commit()

    return {"status": "success", "message": "Code deleted"}


@router.post("/codes/start-expiry-countdown")
def start_expiry_countdown(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Called when the patient navigates away from Manage Access. Any
    still-unused code is meant to be shared right away — this pulls its
    expiry in to CODE_ABANDON_MINUTES from now (if that's sooner than its
    current expiry) so an unshared code doesn't linger for the full 24h
    window. Reuses the existing expiry check everywhere else — no separate
    cleanup job needed."""
    cutoff = datetime.utcnow() + timedelta(minutes=CODE_ABANDON_MINUTES)
    codes = db.query(ShareCode).filter(
        ShareCode.patient_id == current_user.id,
        ShareCode.redeemed_at.is_(None),
        ShareCode.expires_at > datetime.utcnow(),
    ).all()
    for c in codes:
        if c.expires_at > cutoff:
            c.expires_at = cutoff
    db.commit()

    return {"status": "success"}


@router.get("/my-codes")
def get_my_codes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient side: codes I've generated that are still valid (not expired,
    not yet redeemed). The generate-code response only shows the code once,
    in memory — this lets the screen restore it after a remount/navigation
    instead of it silently vanishing while still valid server-side."""
    codes = db.query(ShareCode).filter(
        ShareCode.patient_id == current_user.id,
        ShareCode.redeemed_at.is_(None),
        ShareCode.expires_at > datetime.utcnow(),
    ).order_by(ShareCode.created_at.desc()).all()

    return {
        "status": "success",
        "codes": [
            {"code": c.code, "role": c.role, "expires_at": c.expires_at}
            for c in codes
        ],
    }


@router.post("/redeem-code")
def redeem_code(
    request: RedeemCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if request.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be 'caregiver' or 'doctor'")

    share_code = db.query(ShareCode).filter(
        ShareCode.code == request.code.strip().upper()
    ).first()

    if not share_code:
        raise HTTPException(status_code=404, detail="Invalid code")
    if share_code.redeemed_at is not None:
        raise HTTPException(status_code=400, detail="Code has already been used")
    if share_code.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Code has expired")
    if share_code.patient_id == current_user.id:
        raise HTTPException(status_code=400, detail="You can't redeem your own code")
    if share_code.role != request.role:
        raise HTTPException(
            status_code=400,
            detail=f"This code is for a {share_code.role}, not a {request.role}"
        )

    existing = db.query(AccessGrant).filter(
        AccessGrant.patient_id == share_code.patient_id,
        AccessGrant.linked_user_id == current_user.id,
        AccessGrant.role == share_code.role,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="You already have this access")

    grant = AccessGrant(
        patient_id=share_code.patient_id,
        linked_user_id=current_user.id,
        role=share_code.role,
    )
    db.add(grant)

    share_code.redeemed_at = datetime.utcnow()
    share_code.redeemed_by = current_user.id

    db.commit()
    db.refresh(grant)

    patient = db.query(User).filter(User.id == share_code.patient_id).first()

    return {
        "status": "success",
        "grant_id": str(grant.id),
        "role": grant.role,
        "patient": _serialize_user(patient),
    }


@router.get("/my-links")
def get_my_links(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient side: everyone currently granted access to me."""
    grants = db.query(AccessGrant).filter(
        AccessGrant.patient_id == current_user.id
    ).order_by(AccessGrant.created_at.desc()).all()

    links = []
    for g in grants:
        linked = db.query(User).filter(User.id == g.linked_user_id).first()
        links.append({
            "grant_id": str(g.id),
            "role": g.role,
            "mirror_alerts": g.mirror_alerts,
            "created_at": g.created_at,
            "linked_user": _serialize_user(linked),
        })

    return {"status": "success", "links": links}


@router.delete("/{grant_id}")
def revoke_access(
    grant_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient side: revoke a caregiver/doctor's access immediately."""
    grant = db.query(AccessGrant).filter(
        AccessGrant.id == grant_id,
        AccessGrant.patient_id == current_user.id,
    ).first()

    if not grant:
        raise HTTPException(status_code=404, detail="Access grant not found")

    db.delete(grant)
    db.commit()

    return {"status": "success", "message": "Access revoked"}


@router.get("/my-patients")
def get_my_patients(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Caregiver/doctor side: everyone who has granted me access."""
    grants = db.query(AccessGrant).filter(
        AccessGrant.linked_user_id == current_user.id
    ).order_by(AccessGrant.created_at.desc()).all()

    patients = []
    for g in grants:
        patient = db.query(User).filter(User.id == g.patient_id).first()
        patients.append({
            "grant_id": str(g.id),
            "role": g.role,
            "mirror_alerts": g.mirror_alerts,
            "patient": _serialize_user(patient),
        })

    return {"status": "success", "patients": patients}


@router.patch("/{grant_id}/mirror")
def set_mirror_alerts(
    grant_id: str,
    request: MirrorAlertsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Caregiver side: toggle whether this patient's alarms mirror onto my device."""
    grant = db.query(AccessGrant).filter(
        AccessGrant.id == grant_id,
        AccessGrant.linked_user_id == current_user.id,
    ).first()

    if not grant:
        raise HTTPException(status_code=404, detail="Access grant not found")
    if grant.role != "caregiver":
        raise HTTPException(status_code=400, detail="Alarm mirroring is only available for caregiver access")

    grant.mirror_alerts = request.mirror_alerts
    db.commit()

    return {"status": "success", "mirror_alerts": grant.mirror_alerts}
