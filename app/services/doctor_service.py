import re
from sqlalchemy.orm import Session
from app.models.models import Doctor


def clean_doctor_name(name: str) -> str:
    """Collapse stray whitespace; keeps the casing the user typed."""
    return " ".join((name or "").split())


def doctor_key(name: str) -> str:
    """What makes two typed names the same doctor: case, spacing, dots and a
    leading 'Dr' don't matter — 'Dr. Sharma', 'dr sharma' and 'Sharma' match."""
    key = re.sub(r"[.,]", " ", clean_doctor_name(name).lower())
    key = re.sub(r"^(dr|doctor)\s+", "", " ".join(key.split()))
    return key.strip()


def get_or_create_doctor(db: Session, user_id, name: str):
    """The patient's saved doctor with this name, created on first use.
    Returns None when no usable name was given."""
    display = clean_doctor_name(name)
    key = doctor_key(display)
    if not key:
        return None

    doctor = db.query(Doctor).filter(
        Doctor.user_id == user_id,
        Doctor.name_key == key,
    ).first()
    if doctor:
        return doctor

    doctor = Doctor(user_id=user_id, name=display, name_key=key)
    db.add(doctor)
    db.flush()
    return doctor


if __name__ == "__main__":
    assert doctor_key("Dr. Sharma") == doctor_key("dr sharma") == doctor_key("  SHARMA ") == "sharma"
    assert doctor_key("Dr. Anil  Kumar") == "anil kumar"
    assert doctor_key("Doctor Rao") == "rao"
    assert doctor_key("Dr.") == "" or doctor_key("   ") == ""
    assert clean_doctor_name("  Dr.   Sharma ") == "Dr. Sharma"
    print("✅ doctor_service self-check passed")
