# Jeevan — Backend

The API behind the Jeevan app: it reads a photo of a prescription, pulls out the
medicines, writes a plain-language summary, and keeps prescriptions, reminders,
saved doctors and family/doctor sharing for each user.

## Tech stack

| Layer | Technology |
|---|---|
| Framework | FastAPI + Uvicorn |
| Database | PostgreSQL (hosted on Supabase) via SQLAlchemy |
| Sign-in | Supabase Auth (the app signs in; the backend verifies the token) |
| File storage | Supabase Storage (private bucket, signed URLs) |
| Reading the photo (OCR) | Google Vision API |
| Finding medicines | spaCy + rules in `nlp_service.py` |
| Patient summary | Groq first, Gemini as a second try, plain text as the last resort |
| Config | pydantic-settings, values from `.env` |

## Project structure

```
jeevan-backend/
├── app/
│   ├── api/
│   │   ├── auth.py            register, verify, profile, delete account
│   │   ├── upload.py          prescription upload and processing
│   │   ├── prescriptions.py   prescription history
│   │   ├── reminders.py       medicine and appointment reminders
│   │   ├── doctors.py         saved-doctor suggestions
│   │   ├── access.py          share codes and caregiver/doctor links
│   │   └── patients.py        what a linked caregiver/doctor can see
│   ├── core/
│   │   ├── config.py          settings read from .env
│   │   ├── database.py        database connection
│   │   ├── deps.py            signed-in user and patient-access checks
│   │   └── supabase_client.py Supabase client and token verification
│   ├── models/models.py       database tables
│   ├── services/
│   │   ├── ocr_service.py     Google Vision OCR
│   │   ├── nlp_service.py     medicine and date extraction
│   │   ├── summary_service.py structured summary
│   │   ├── ai_service.py      Groq / Gemini patient summary
│   │   ├── reminder_service.py reminder schedule
│   │   ├── doctor_service.py  saved doctors
│   │   └── storage_service.py Supabase Storage upload, signed URL, delete
│   ├── utils/                 small helpers (visit labels, clock)
│   └── main.py                app entry point
├── tests/                     pytest suite (no external services needed)
├── .env                       secrets — never commit
├── requirements.txt           runtime dependencies
└── requirements-dev.txt       runtime + test dependencies
```

## Setup

```bash
git clone https://github.com/ishan-sinha-dev/jeevan-backend.git
cd jeevan-backend
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac/Linux
pip install -r requirements-dev.txt
```

Create a `.env` file in the project root:

```
APP_NAME=Jeevan
DEBUG=True
VERSION=1.0.0

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SECRET_KEY=your-supabase-secret-key
SUPABASE_STORAGE_BUCKET=prescriptions
DATABASE_URL=postgresql://user:password@host:5432/postgres

GOOGLE_CLOUD_CREDENTIALS_PATH=google-vision-credentials.json

GROQ_API_KEY=your-groq-key
GEMINI_API_KEY=your-gemini-key
```

| Variable | What it is |
|---|---|
| `DEBUG` | Debug mode. Off if not set. |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | Supabase project and its server-side secret key |
| `SUPABASE_STORAGE_BUCKET` | Bucket for prescription photos (default `prescriptions`) |
| `DATABASE_URL` | PostgreSQL connection string (the Supabase one) |
| `GOOGLE_CLOUD_CREDENTIALS_PATH` | Path to the Google Vision service-account JSON |
| `GROQ_API_KEY` | Groq key. Leave out to skip Groq. |
| `GROQ_MODEL` | Optional. Groq model name (default `openai/gpt-oss-120b`). |
| `GEMINI_API_KEY` | Gemini key. Leave out to skip Gemini. |
| `CORS_ORIGINS` | Optional. Websites allowed to call the API from a browser, comma-separated. Empty means none; the mobile app does not need it. |

## Run

```bash
python -m uvicorn app.main:app --reload
```

API docs: `http://127.0.0.1:8000/docs`. Tables are created on first start.

To test from a real phone on the same Wi-Fi, add `--host 0.0.0.0` and set
`LOCAL_OVERRIDE` in the app's `src/config/api.js`.

## Tests

```bash
python -m pytest tests
```

The tests run the real API against an in-memory database with sign-in, storage,
OCR and AI replaced by stand-ins, so they need no keys and cost nothing.

## API endpoints

Every endpoint except `/`, `/health`, `/auth/register` and `/auth/verify` needs
`Authorization: Bearer <Supabase access token>`.

### Auth
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create the user's profile after sign-up |
| POST | `/auth/verify` | Check a token and whether the user is registered |
| GET | `/auth/me` | The signed-in user's profile |
| DELETE | `/auth/delete-account` | Delete the account and everything it owns |

### Upload
| Method | Endpoint | Description |
|---|---|---|
| POST | `/upload/prescription` | Upload a photo (JPG/PNG, up to 10 MB) and process it |
| POST | `/upload/test-ocr` | OCR only |
| POST | `/upload/test-nlp` | Full reading pipeline, nothing saved |
| POST | `/upload/test-storage` | Storage upload only |

### Prescriptions
| Method | Endpoint | Description |
|---|---|---|
| GET | `/prescriptions/` | All prescriptions |
| GET | `/prescriptions/{id}` | One prescription |
| DELETE | `/prescriptions/{id}` | Delete a prescription and its photo |

### Reminders
| Method | Endpoint | Description |
|---|---|---|
| POST | `/reminders/medicine` | Create a medicine reminder |
| POST | `/reminders/medicine/bulk` | Create several medicine reminders |
| POST | `/reminders/appointment` | Create an appointment reminder |
| GET | `/reminders/` | All reminders |
| GET | `/reminders/pending-appointments` | Past appointments not yet marked |
| PUT | `/reminders/{id}` | Update a reminder |
| PATCH | `/reminders/{id}/taken` | Mark a medicine as taken |
| PATCH | `/reminders/{id}/confirm` | Accept an appointment a doctor proposed |
| PATCH | `/reminders/{id}/attendance` | Mark an appointment attended or missed |
| DELETE | `/reminders/{id}` | Delete a reminder |

### Doctors
| Method | Endpoint | Description |
|---|---|---|
| GET | `/doctors/` | Saved doctors, for suggestions |

### Sharing (caregivers and doctors)
| Method | Endpoint | Description |
|---|---|---|
| POST | `/access/generate-code` | Create a share code |
| GET | `/access/my-codes` | The user's active share codes |
| POST | `/access/codes/start-expiry-countdown` | Shorten the life of unused codes |
| DELETE | `/access/codes/{code}` | Cancel a share code |
| POST | `/access/redeem-code` | Redeem a code to link to a patient |
| GET | `/access/my-links` | Who can see the user's records |
| GET | `/access/my-patients` | Patients the user is linked to |
| PATCH | `/access/{grant_id}/mirror` | Turn mirrored alerts on or off |
| DELETE | `/access/{grant_id}` | Remove a link |

### Linked patients
| Method | Endpoint | Description |
|---|---|---|
| GET | `/patients/{patient_id}/prescriptions` | A linked patient's prescriptions |
| GET | `/patients/{patient_id}/appointments` | A linked patient's appointments |
| GET | `/patients/{patient_id}/reminders` | A linked patient's reminders |
| POST | `/patients/{patient_id}/appointments` | Propose an appointment (doctors) |

## How an upload is processed

```
Prescription photo
        ↓
Google Vision OCR — reads the handwriting
        ↓
nlp_service — finds medicines, dose, frequency, duration, date
        ↓
summary_service — structured summary
        ↓
ai_service — friendly description (Groq → Gemini → plain text)
        ↓
reminder_service — suggested reminder schedule
        ↓
Supabase Storage — photo saved (only after the steps above worked)
        ↓
PostgreSQL — everything saved; the photo is removed again if this fails
```

## Notes

- Never commit `.env` or credential JSON files.
- Photos are private; the API hands out signed URLs that expire after 60 minutes.
- Schema changes are applied in `app/main.py` at startup; there are no migration files yet.
