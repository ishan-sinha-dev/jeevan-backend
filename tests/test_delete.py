from datetime import datetime, timedelta

import pytest

from app.models.models import (
    AccessGrant, Doctor, Medicine, Prescription, Reminder, ShareCode, User,
)


@pytest.fixture()
def deleted_images(monkeypatch):
    """Records which stored files the API asked to delete."""
    removed = []
    import app.api.auth as auth_api
    import app.api.prescriptions as prescriptions_api

    def fake_delete(path):
        removed.append(path)
        return True

    monkeypatch.setattr(prescriptions_api, "delete_prescription_image", fake_delete, raising=False)
    monkeypatch.setattr(auth_api, "delete_prescription_image", fake_delete, raising=False)
    return removed


@pytest.fixture()
def deleted_auth_users(monkeypatch):
    removed = []
    import app.api.auth as auth_api

    class FakeAdmin:
        def delete_user(self, uid):
            removed.append(uid)

    class FakeSupabase:
        class auth:
            admin = FakeAdmin()

    monkeypatch.setattr(auth_api, "supabase", FakeSupabase)
    return removed


def _prescription(db, user, path="prescriptions/u/scan.jpg", doctor=None):
    p = Prescription(user_id=user.id, file_url=path, doctor_id=doctor.id if doctor else None)
    db.add(p)
    db.flush()
    m = Medicine(prescription_id=p.id, user_id=user.id, name="Paracetamol")
    db.add(m)
    db.flush()
    return p, m


def test_delete_prescription_removes_its_image(client, db, user, deleted_images):
    p, _ = _prescription(db, user)
    db.commit()

    res = client.delete(f"/prescriptions/{p.id}")

    assert res.status_code == 200
    assert db.query(Prescription).count() == 0
    assert db.query(Medicine).count() == 0
    assert deleted_images == ["prescriptions/u/scan.jpg"]


def test_delete_prescription_with_reminders_keeps_them_unlinked(client, db, user, deleted_images):
    p, m = _prescription(db, user)
    when = datetime.utcnow() + timedelta(days=1)
    med_reminder = Reminder(user_id=user.id, medicine_id=m.id, title="Paracetamol",
                            reminder_type="medicine", scheduled_time=when)
    visit = Reminder(user_id=user.id, title="Dr Rao", reminder_type="appointment",
                     scheduled_time=when, linked_prescription_id=p.id)
    db.add_all([med_reminder, visit])
    db.commit()

    res = client.delete(f"/prescriptions/{p.id}")

    assert res.status_code == 200
    assert db.query(Prescription).count() == 0
    reminders = db.query(Reminder).all()
    assert len(reminders) == 2
    assert all(r.medicine_id is None and r.linked_prescription_id is None for r in reminders)


def test_delete_prescription_of_another_user_is_not_found(client, db, deleted_images):
    other = User(supabase_uid="uid-other", email="other@example.com")
    db.add(other)
    db.flush()
    p, _ = _prescription(db, other)
    db.commit()

    res = client.delete(f"/prescriptions/{p.id}")

    assert res.status_code == 404
    assert db.query(Prescription).count() == 1
    assert deleted_images == []


def test_delete_account_removes_everything_the_user_owns(
    client, db, user, deleted_images, deleted_auth_users
):
    other = User(supabase_uid="uid-other", email="other@example.com")
    db.add(other)
    db.flush()
    doctor = Doctor(user_id=user.id, name="Dr Rao", name_key="rao")
    db.add(doctor)
    db.flush()
    p, m = _prescription(db, user, path="prescriptions/u/a.jpg", doctor=doctor)
    when = datetime.utcnow() + timedelta(days=1)
    db.add_all([
        Reminder(user_id=user.id, medicine_id=m.id, title="Paracetamol",
                 reminder_type="medicine", scheduled_time=when),
        Reminder(user_id=user.id, title="Dr Rao", reminder_type="appointment",
                 scheduled_time=when, linked_prescription_id=p.id),
        # An appointment this user proposed, as a doctor, for another patient.
        Reminder(user_id=other.id, title="Follow-up", reminder_type="appointment",
                 scheduled_time=when, proposed_by=user.id),
        AccessGrant(patient_id=user.id, linked_user_id=other.id, role="caregiver"),
        AccessGrant(patient_id=other.id, linked_user_id=user.id, role="doctor"),
        ShareCode(code="AAA111", patient_id=user.id, role="caregiver", expires_at=when),
        ShareCode(code="BBB222", patient_id=other.id, role="doctor", expires_at=when,
                  redeemed_by=user.id, redeemed_at=datetime.utcnow()),
    ])
    db.commit()
    user_id, other_id = user.id, other.id

    res = client.delete("/auth/delete-account")

    assert res.status_code == 200
    db.expire_all()
    assert db.get(User, user_id) is None
    assert db.query(Prescription).count() == 0
    assert db.query(Medicine).count() == 0
    assert db.query(Doctor).count() == 0
    assert db.query(AccessGrant).count() == 0
    assert deleted_images == ["prescriptions/u/a.jpg"]
    assert deleted_auth_users == ["uid-patient"]

    # The other user's own data survives, minus the links to the deleted account.
    assert db.get(User, other_id) is not None
    kept = db.query(Reminder).one()
    assert kept.user_id == other_id and kept.proposed_by is None
    code = db.query(ShareCode).one()
    assert code.patient_id == other_id and code.redeemed_by is None
