from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import Doctor, Prescription, User
from app.services.doctor_service import doctor_key

router = APIRouter(prefix="/doctors", tags=["Doctors"])


@router.get("/")
def list_doctors(
    q: str = Query("", description="What the user has typed so far; empty lists everyone"),
    limit: int = Query(8, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """The patient's saved doctors, most recently visited first, for the
    suggestions under the doctor-name field. `last_hospital` is the place of
    their latest visit — handed back so picking a doctor can prefill it, while
    still letting the user type a different one."""
    doctors = db.query(Doctor).filter(Doctor.user_id == current_user.id).all()

    key = doctor_key(q)
    result = []
    for d in doctors:
        if key and key not in d.name_key:
            continue
        prescriptions = sorted(
            d.prescriptions,
            key=lambda p: p.prescription_date or p.created_at,
            reverse=True,
        )
        hospitals = []
        for p in prescriptions:
            if p.hospital and p.hospital not in hospitals:
                hospitals.append(p.hospital)
        last_visit = (prescriptions[0].prescription_date or prescriptions[0].created_at) if prescriptions else d.created_at
        # Names that start with what was typed come first, then most recent visit.
        result.append((0 if key and d.name_key.startswith(key) else 1, last_visit, d, hospitals, len({
            (p.prescription_date or p.created_at).date() for p in prescriptions
        })))

    result.sort(key=lambda row: (row[0], -row[1].timestamp()))

    return {
        "status": "success",
        "doctors": [
            {
                "doctor_id": str(d.id),
                "name": d.name,
                "last_hospital": hospitals[0] if hospitals else None,
                "hospitals": hospitals,
                "visit_count": visits,
            }
            for _, _, d, hospitals, visits in result[:limit]
        ],
    }
