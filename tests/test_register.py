import app.api.auth as auth_api
from app.models.models import User


def _signed_in_as(monkeypatch, claims):
    monkeypatch.setattr(auth_api, "verify_supabase_token", lambda token: claims)


def test_register_uses_the_verified_email_not_the_one_typed(client, db, monkeypatch):
    _signed_in_as(monkeypatch, {"sub": "uid-new", "email": "real@example.com"})

    res = client.post("/auth/register", json={
        "token": "t", "full_name": "New User", "email": "someone-else@example.com",
    })

    assert res.status_code == 200
    created = db.query(User).filter(User.supabase_uid == "uid-new").one()
    assert created.email == "real@example.com"


def test_register_falls_back_to_typed_email_for_phone_sign_ins(client, db, monkeypatch):
    _signed_in_as(monkeypatch, {"sub": "uid-phone", "phone": "+911234567890"})

    res = client.post("/auth/register", json={
        "token": "t", "full_name": "Phone User", "email": "typed@example.com",
    })

    assert res.status_code == 200
    created = db.query(User).filter(User.supabase_uid == "uid-phone").one()
    assert created.email == "typed@example.com"


def test_register_rejects_an_invalid_token(client, monkeypatch):
    _signed_in_as(monkeypatch, None)

    res = client.post("/auth/register", json={"token": "bad", "full_name": "X"})

    assert res.status_code == 401
