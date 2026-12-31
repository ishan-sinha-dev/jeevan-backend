"""Test setup: the real FastAPI app on a throwaway in-memory database.

Nothing here touches Supabase, Google Vision, Groq or Gemini — the database is
SQLite in memory (with foreign keys enforced, as Postgres does) and the
signed-in user is injected directly instead of verifying a token.
"""
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.deps import get_current_user
from app.main import app
from app.models.models import User


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _enforce_foreign_keys(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def user(db):
    u = User(supabase_uid="uid-patient", email="patient@example.com", full_name="Patient")
    db.add(u)
    db.commit()
    return u


@pytest.fixture()
def client(db, user):
    """A client signed in as `user`. Not used as a context manager, so the
    app's startup hook (which talks to the real database) never runs."""
    user_id = user.id

    def _get_db():
        yield db

    def _current_user(session=Depends(get_db)):
        return session.get(User, user_id)

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user] = _current_user
    yield TestClient(app)
    app.dependency_overrides.clear()
