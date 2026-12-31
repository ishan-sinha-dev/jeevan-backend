from fastapi import FastAPI
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import engine, Base
from app.api import auth, upload, prescriptions, reminders, access, patients, doctors
import app.models.models

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    debug=settings.DEBUG
)

# The mobile app is not a browser, so it needs no CORS at all. Websites may
# call the API only if they are listed in CORS_ORIGINS (comma-separated).
# Sign-in is a bearer token, not a cookie, so credentials stay off.
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

@app.on_event("startup")
async def startup_event():
    Base.metadata.create_all(bind=engine)
    # create_all makes new tables but never adds columns to one that already
    # exists, so the doctor-visit columns on prescriptions are added here.
    # Idempotent: IF NOT EXISTS makes it a no-op once they're there.
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS doctor_id UUID REFERENCES doctors(id)"))
        conn.execute(text("ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS hospital VARCHAR"))
    print("✅ Database tables created successfully")
    import app.services.ai_service  # noqa: F401 — builds the AI clients at startup
    print("✅ All services ready")

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(prescriptions.router)
app.include_router(reminders.router)
app.include_router(access.router)
app.include_router(patients.router)
app.include_router(doctors.router)

@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "running"
    }

@app.get("/health")
def health():
    return {"status": "ok"}
