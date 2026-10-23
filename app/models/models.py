from sqlalchemy import Column, String, Boolean, DateTime, Text, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
from datetime import datetime
import uuid

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supabase_uid = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=True)
    phone = Column(String, unique=True, nullable=True)
    full_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    prescriptions = relationship("Prescription", back_populates="user")
    doctors = relationship("Doctor", back_populates="user")
    reminders = relationship("Reminder", back_populates="user", foreign_keys="Reminder.user_id")


class Doctor(Base):
    """A doctor the patient has seen, saved so their name can be suggested next
    time and their prescriptions grouped as visits. Identified by name only
    (name_key = lowercased, 'Dr.' stripped) because one doctor can sit at more
    than one hospital — the hospital belongs to each prescription, not here.
    Not the same thing as a linked doctor *account* (AccessGrant role="doctor")."""
    __tablename__ = "doctors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    name_key = Column(String, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="doctors")
    prescriptions = relationship("Prescription", back_populates="doctor")


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=True)
    file_url = Column(String, nullable=False)
    file_type = Column(String, nullable=True)
    ocr_text = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    ai_description = Column(Text, nullable=True)
    nlp_result = Column(JSON, nullable=True)
    # Date the medicines were actually prescribed — read off the document
    # itself (the "Date:" line OCR picks up) when legible, otherwise falls
    # back to the upload time. Distinct from created_at (always upload time)
    # and is what visit history/ordering is based on.
    prescription_date = Column(DateTime, nullable=True)
    # Set when the report is tied to a doctor visit. Visit numbers ("1st Visit")
    # only exist for prescriptions that have a doctor; hospital is per visit.
    doctor_id = Column(UUID(as_uuid=True), ForeignKey("doctors.id"), nullable=True)
    hospital = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="prescriptions")
    doctor = relationship("Doctor", back_populates="prescriptions")
    medicines = relationship("Medicine", back_populates="prescription")


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    prescription_id = Column(UUID(as_uuid=True), ForeignKey("prescriptions.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    form = Column(String, nullable=True)
    dosage = Column(String, nullable=True)
    frequency = Column(String, nullable=True)
    duration = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    prescription = relationship("Prescription", back_populates="medicines")


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    medicine_id = Column(UUID(as_uuid=True), ForeignKey("medicines.id"), nullable=True)
    title = Column(String, nullable=False)
    reminder_type = Column(String, nullable=False)  # medicine or appointment
    scheduled_time = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True)
    is_taken = Column(Boolean, default=False)

    # Medicine specific
    dosage = Column(String, nullable=True)

    # Appointment specific
    doctor_name = Column(String, nullable=True)
    location = Column(String, nullable=True)
    notes = Column(String, nullable=True)

    # Appointment attendance
    # pending, attended, missed, rescheduled
    appointment_status = Column(String, nullable=True)
    attended_at = Column(DateTime, nullable=True)

    # Linked prescription after appointment
    linked_prescription_id = Column(
        UUID(as_uuid=True),
        ForeignKey("prescriptions.id"),
        nullable=True
    )

    # Doctor-proposed appointments: set when a linked doctor creates this
    # reminder on the patient's behalf; confirmed_at is set once the patient
    # accepts it (that's also the moment alarms get scheduled client-side).
    proposed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    confirmed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="reminders", foreign_keys=[user_id])


class AccessGrant(Base):
    """A patient granting a caregiver or doctor account read access to their
    records, created by redeeming a ShareCode. One row per relationship."""
    __tablename__ = "access_grants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    linked_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    role = Column(String, nullable=False)  # "caregiver" or "doctor"

    # Caregiver-only: mirror the patient's medicine/appointment alarms onto
    # the caregiver's own device. Meaningless for role="doctor".
    mirror_alerts = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    patient = relationship("User", foreign_keys=[patient_id])
    linked_user = relationship("User", foreign_keys=[linked_user_id])


class ShareCode(Base):
    """Short-lived, single-use code a patient generates to hand to a
    caregiver/doctor. Redeeming it creates the AccessGrant."""
    __tablename__ = "share_codes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String, unique=True, nullable=False, index=True)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    role = Column(String, nullable=False)  # "caregiver" or "doctor"
    expires_at = Column(DateTime, nullable=False)
    redeemed_at = Column(DateTime, nullable=True)
    redeemed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    patient = relationship("User", foreign_keys=[patient_id])
